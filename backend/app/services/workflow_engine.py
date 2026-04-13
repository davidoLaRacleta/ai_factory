"""
Workflow Engine
===============
Executes a workflow DAG with:
- Topological ordering of nodes
- Conditional dependencies (AND / OR logic)
- Per-node token & cost tracking
- Async node handlers
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime
from typing import Any

import networkx as nx
import structlog

from app.schemas.schemas import WorkflowDefinition, WorkflowNodeDef, ConditionRule
from app.services.node_handlers import NodeHandlerRegistry

logger = structlog.get_logger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Condition evaluator
# ──────────────────────────────────────────────────────────────────────────────

def _resolve_field(data: dict, field_path: str) -> Any:
    """Walk dot-notation path in a dict. e.g. 'output.documents'."""
    parts = field_path.split(".")
    current: Any = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


OPERATORS = {
    "eq":        lambda a, b: a == b,
    "ne":        lambda a, b: a != b,
    "gt":        lambda a, b: a is not None and a > b,
    "lt":        lambda a, b: a is not None and a < b,
    "gte":       lambda a, b: a is not None and a >= b,
    "lte":       lambda a, b: a is not None and a <= b,
    "contains":  lambda a, b: b in (a or []),
    "not_contains": lambda a, b: b not in (a or []),
    "length_gt": lambda a, b: isinstance(a, (list, str)) and len(a) > b,
    "length_lt": lambda a, b: isinstance(a, (list, str)) and len(a) < b,
    "length_eq": lambda a, b: isinstance(a, (list, str)) and len(a) == b,
    "is_null":   lambda a, _: a is None,
    "is_not_null": lambda a, _: a is not None,
}


def evaluate_condition(rule: ConditionRule, node_results: dict[str, dict]) -> bool:
    """Return True if a single condition rule is satisfied."""
    node_data = node_results.get(rule.node_id, {})
    actual = _resolve_field(node_data, rule.field)
    op_fn = OPERATORS.get(rule.operator)
    if op_fn is None:
        logger.warning("unknown_operator", operator=rule.operator)
        return False
    try:
        return bool(op_fn(actual, rule.value))
    except Exception as e:
        logger.error("condition_eval_error", error=str(e), rule=rule.model_dump())
        return False


def evaluate_dependency(dep, node_results: dict[str, dict]) -> bool:
    """Evaluate all conditions for one dependency (AND / OR)."""
    if not dep.conditions:
        # No conditions ⟹ only require that the node ran successfully
        node_data = node_results.get(dep.node_id, {})
        return node_data.get("status") == "success"

    results = [evaluate_condition(c, node_results) for c in dep.conditions]
    if dep.condition_logic.upper() == "OR":
        return any(results)
    return all(results)


# ──────────────────────────────────────────────────────────────────────────────
# Execution context
# ──────────────────────────────────────────────────────────────────────────────

class NodeResult:
    def __init__(self, node_id: str, node_type: str):
        self.id = str(uuid.uuid4())
        self.node_id = node_id
        self.node_type = node_type
        self.status: str = "pending"
        self.inputs: dict = {}
        self.outputs: dict = {}
        self.error: str | None = None
        self.model: str | None = None
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.cost_usd: float = 0.0
        self.duration_ms: int | None = None
        self.started_at: datetime | None = None
        self.completed_at: datetime | None = None


class ExecutionContext:
    """Shared mutable state passed between nodes during a run."""

    def __init__(self, workflow_def: WorkflowDefinition, initial_inputs: dict):
        self.workflow_def = workflow_def
        self.global_inputs = initial_inputs
        # node_id → dict with status, output, tokens, etc.
        self.node_results: dict[str, dict] = {}
        self.node_log_objects: list[NodeResult] = []

    def record_result(self, result: NodeResult):
        self.node_log_objects.append(result)
        self.node_results[result.node_id] = {
            "status": result.status,
            "output": result.outputs,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "cost_usd": result.cost_usd,
            "error": result.error,
        }

    def resolve_input_ref(self, ref: str) -> Any:
        """
        Resolve an input reference like:
          - 'global.query'          → initial_inputs['query']
          - 'query_expansion.output.expanded_queries'
        """
        parts = ref.split(".", 1)
        if parts[0] == "global":
            return _resolve_field(self.global_inputs, parts[1] if len(parts) > 1 else "")
        node_id = parts[0]
        rest = parts[1] if len(parts) > 1 else ""
        node_data = self.node_results.get(node_id, {})
        return _resolve_field(node_data, rest)


# ──────────────────────────────────────────────────────────────────────────────
# Workflow Engine
# ──────────────────────────────────────────────────────────────────────────────

class WorkflowEngine:

    def __init__(self, handler_registry: NodeHandlerRegistry | None = None):
        self.registry = handler_registry or NodeHandlerRegistry()

    # ── Build DAG ──────────────────────────────────────────────────────────────

    @staticmethod
    def build_dag(workflow_def: WorkflowDefinition) -> nx.DiGraph:
        g = nx.DiGraph()
        for node in workflow_def.nodes:
            g.add_node(node.id, definition=node)
        for node in workflow_def.nodes:
            for dep in node.depends_on:
                g.add_edge(dep.node_id, node.id)
        # Also add edges from the explicit edge list (visual graph)
        for edge in workflow_def.edges:
            if not g.has_edge(edge.from_node, edge.to_node):
                g.add_edge(edge.from_node, edge.to_node)
        if not nx.is_directed_acyclic_graph(g):
            raise ValueError("Workflow contains a cycle — not a valid DAG.")
        return g

    # ── Node execution ─────────────────────────────────────────────────────────

    async def _run_node(
        self,
        node_def: WorkflowNodeDef,
        ctx: ExecutionContext,
    ) -> NodeResult:
        result = NodeResult(node_id=node_def.id, node_type=node_def.type)
        result.started_at = datetime.utcnow()
        t0 = time.monotonic()

        # ── Check dependencies ──────────────────────────────────────────────
        skip = False
        for dep in node_def.depends_on:
            dep_node_data = ctx.node_results.get(dep.node_id)
            if dep_node_data is None:
                # Predecessor didn't run at all → skip
                skip = True
                break
            if not evaluate_dependency(dep, ctx.node_results):
                skip = True
                break

        if skip:
            result.status = "skipped"
            result.completed_at = datetime.utcnow()
            ctx.record_result(result)
            logger.info("node_skipped", node_id=node_def.id)
            return result

        # ── Resolve inputs from context ─────────────────────────────────────
        resolved_inputs: dict[str, Any] = dict(ctx.global_inputs)
        resolved_inputs["_node_results"] = ctx.node_results
        result.inputs = resolved_inputs

        # ── Dispatch to handler ─────────────────────────────────────────────
        handler = self.registry.get(node_def.type)
        if handler is None:
            result.status = "failed"
            result.error = f"No handler registered for node type '{node_def.type}'"
            logger.error("no_handler", node_id=node_def.id, node_type=node_def.type)
        else:
            try:
                handler_output = await handler(node_def.config, resolved_inputs, ctx)
                result.outputs = handler_output.get("output", {})
                result.model = handler_output.get("model")
                result.input_tokens = handler_output.get("input_tokens", 0)
                result.output_tokens = handler_output.get("output_tokens", 0)
                result.cost_usd = handler_output.get("cost_usd", 0.0)
                result.status = "success"
            except Exception as exc:
                result.status = "failed"
                result.error = str(exc)
                logger.exception("node_execution_error", node_id=node_def.id, error=str(exc))

        result.completed_at = datetime.utcnow()
        result.duration_ms = int((time.monotonic() - t0) * 1000)
        ctx.record_result(result)
        return result

    # ── Main entry point ───────────────────────────────────────────────────────

    async def run(
        self,
        workflow_def: WorkflowDefinition,
        inputs: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Execute the workflow. Returns a summary dict with outputs, tokens, cost, logs.
        """
        dag = self.build_dag(workflow_def)
        ctx = ExecutionContext(workflow_def, inputs)

        # Topological execution — process layers in parallel where possible
        ordered_layers = list(nx.topological_generations(dag))

        final_outputs: dict = {}

        for layer in ordered_layers:
            tasks = []
            for node_id in layer:
                node_def: WorkflowNodeDef = dag.nodes[node_id]["definition"]
                tasks.append(self._run_node(node_def, ctx))
            await asyncio.gather(*tasks)

        # Collect outputs from terminal nodes (no successors)
        terminal_nodes = [n for n in dag.nodes if dag.out_degree(n) == 0]
        for n in terminal_nodes:
            nd = ctx.node_results.get(n, {})
            final_outputs[n] = nd.get("output", {})

        # Aggregate token / cost
        total_input_tokens = sum(r.input_tokens for r in ctx.node_log_objects)
        total_output_tokens = sum(r.output_tokens for r in ctx.node_log_objects)
        total_cost = sum(r.cost_usd for r in ctx.node_log_objects)

        status = "success"
        for r in ctx.node_log_objects:
            if r.status == "failed":
                status = "failed"
                break

        return {
            "status": status,
            "outputs": final_outputs,
            "total_input_tokens": total_input_tokens,
            "total_output_tokens": total_output_tokens,
            "total_cost_usd": total_cost,
            "node_logs": ctx.node_log_objects,
        }
