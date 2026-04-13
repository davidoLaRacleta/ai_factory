"""
Node Handlers
=============
Each handler is an async callable with signature:
    async def handler(config, inputs, ctx) -> dict

Returned dict must include at minimum:
    {
        "output": {...},          # data passed to downstream nodes
        "model": "...",           # optional
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Awaitable

import httpx
import structlog
from jinja2 import Template

from app.core.config import settings

logger = structlog.get_logger(__name__)

HandlerFn = Callable[[dict, dict, Any], Awaitable[dict]]


# ──────────────────────────────────────────────────────────────────────────────
# Registry
# ──────────────────────────────────────────────────────────────────────────────

class NodeHandlerRegistry:
    def __init__(self):
        self._handlers: dict[str, HandlerFn] = {}
        self._register_defaults()

    def register(self, node_type: str):
        def decorator(fn: HandlerFn):
            self._handlers[node_type] = fn
            return fn
        return decorator

    def get(self, node_type: str) -> HandlerFn | None:
        return self._handlers.get(node_type)

    def _register_defaults(self):
        # Wire up all handlers defined below
        self._handlers = {
            "llm":             llm_handler,
            "retriever":       retriever_handler,
            "query_expansion": query_expansion_handler,
            "reranker":        reranker_handler,
            "prompt":          prompt_handler,
            "transform":       transform_handler,
            "http":            http_handler,
            "input":           passthrough_handler,
            "output":          passthrough_handler,
            "condition":       condition_handler,
        }


# ──────────────────────────────────────────────────────────────────────────────
# Cost helper
# ──────────────────────────────────────────────────────────────────────────────

def compute_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    costs = settings.TOKEN_COSTS.get(model, {"input": 0.0, "output": 0.0})
    return (input_tokens * costs["input"] + output_tokens * costs["output"]) / 1000


# ──────────────────────────────────────────────────────────────────────────────
# LLM handler (Anthropic / OpenAI)
# ──────────────────────────────────────────────────────────────────────────────

async def llm_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    config:
        provider: anthropic | openai
        model: claude-sonnet-4-6
        system_prompt: "..."
        prompt_template: "..."       # Jinja2 template
        max_tokens: 1024
        temperature: 0.0
    """
    provider = config.get("provider", "anthropic")
    model = config.get("model", "claude-sonnet-4-6")
    system_prompt = config.get("system_prompt", "You are a helpful assistant.")
    prompt_template = config.get("prompt_template", "{{ query }}")
    max_tokens = config.get("max_tokens", 1024)
    temperature = config.get("temperature", 0.0)

    # Render prompt
    rendered = Template(prompt_template).render(**inputs)

    input_tokens = 0
    output_tokens = 0
    response_text = ""

    if provider == "anthropic":
        try:
            import anthropic
            client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
            msg = await client.messages.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt,
                messages=[{"role": "user", "content": rendered}],
            )
            response_text = msg.content[0].text
            input_tokens = msg.usage.input_tokens
            output_tokens = msg.usage.output_tokens
        except Exception as e:
            logger.warning("anthropic_error_using_mock", error=str(e))
            response_text = f"[MOCK LLM response for: {rendered[:80]}...]"
            input_tokens = len(rendered.split())
            output_tokens = 50

    elif provider == "openai":
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            resp = await client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": rendered},
                ],
            )
            response_text = resp.choices[0].message.content
            input_tokens = resp.usage.prompt_tokens
            output_tokens = resp.usage.completion_tokens
        except Exception as e:
            logger.warning("openai_error_using_mock", error=str(e))
            response_text = f"[MOCK OpenAI response]"
            input_tokens = len(rendered.split())
            output_tokens = 50
    else:
        response_text = f"[Unknown provider: {provider}]"

    cost = compute_cost(model, input_tokens, output_tokens)

    return {
        "output": {"text": response_text, "prompt": rendered},
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": cost,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Retriever (OpenSearch)
# ──────────────────────────────────────────────────────────────────────────────

async def retriever_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    config:
        index: str
        top_k: int (default 5)
        search_type: lexical | semantic | hybrid
        query_field: str  (which input field to use as query)
    """
    from app.services.opensearch_service import OpenSearchService

    index = config.get("index", "default")
    top_k = config.get("top_k", 5)
    search_type = config.get("search_type", "hybrid")
    query_field = config.get("query_field", "query")

    # Support reading from a predecessor node's output
    query = inputs.get(query_field) or inputs.get("query", "")
    node_results = inputs.get("_node_results", {})

    # Try to get expanded queries from a query_expansion node
    expanded = None
    for nid, ndata in node_results.items():
        expanded_list = (ndata.get("output") or {}).get("expanded_queries")
        if expanded_list:
            expanded = expanded_list
            break

    queries_to_run = expanded if expanded else [query]

    try:
        svc = OpenSearchService()
        all_docs = []
        seen_ids = set()
        for q in queries_to_run:
            docs = await svc.search(index=index, query=q, top_k=top_k, search_type=search_type)
            for d in docs:
                if d.get("id") not in seen_ids:
                    all_docs.append(d)
                    seen_ids.add(d.get("id"))
        documents = all_docs[:top_k]
    except Exception as e:
        logger.warning("opensearch_error_using_mock", error=str(e))
        documents = [
            {"id": f"doc_{i}", "text": f"Mock document {i} for query: {query}", "score": 1.0 - i * 0.1}
            for i in range(min(top_k, 3))
        ]

    return {
        "output": {"documents": documents, "count": len(documents)},
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Query expansion
# ──────────────────────────────────────────────────────────────────────────────

async def query_expansion_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """Expand a query into N variants using an LLM."""
    model = config.get("model", "claude-3-haiku-20240307")
    num_variants = config.get("num_variants", 3)
    query = inputs.get("query", "")

    expansion_prompt = (
        f"Generate {num_variants} alternative phrasings of the following search query. "
        f"Return ONLY a JSON array of strings, no explanation.\n\nQuery: {query}"
    )

    result = await llm_handler(
        config={
            "provider": config.get("provider", "anthropic"),
            "model": model,
            "system_prompt": "You are a query expansion expert. Respond only with valid JSON.",
            "prompt_template": expansion_prompt,
            "max_tokens": 512,
            "temperature": 0.7,
        },
        inputs=inputs,
        ctx=ctx,
    )

    try:
        text = result["output"]["text"]
        # Extract JSON array
        match = re.search(r'\[.*?\]', text, re.DOTALL)
        if match:
            expanded_queries = json.loads(match.group())
        else:
            expanded_queries = [query]
    except Exception:
        expanded_queries = [query]

    # Always include original
    if query not in expanded_queries:
        expanded_queries.insert(0, query)

    return {
        "output": {"expanded_queries": expanded_queries, "original_query": query},
        "model": result.get("model"),
        "input_tokens": result.get("input_tokens", 0),
        "output_tokens": result.get("output_tokens", 0),
        "cost_usd": result.get("cost_usd", 0.0),
    }


# ──────────────────────────────────────────────────────────────────────────────
# Reranker
# ──────────────────────────────────────────────────────────────────────────────

async def reranker_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    Re-rank retrieved documents. Calls a cross-encoder or LLM-based scoring.
    config:
        top_k: int
        source_node: str   (node_id that produced documents)
    """
    top_k = config.get("top_k", 5)
    node_results = inputs.get("_node_results", {})

    # Find documents from any retriever node
    documents = []
    for _nid, ndata in node_results.items():
        docs = (ndata.get("output") or {}).get("documents", [])
        if docs:
            documents = docs
            break

    query = inputs.get("query", "")

    # Simple score-based sort (replace with actual cross-encoder in production)
    reranked = sorted(documents, key=lambda d: d.get("score", 0), reverse=True)[:top_k]

    return {
        "output": {"documents": reranked, "count": len(reranked)},
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Prompt (template renderer)
# ──────────────────────────────────────────────────────────────────────────────

async def prompt_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    Render a Jinja2 prompt template. Often used as input to an LLM node.
    config:
        template: str   (Jinja2)
        OR prompt_name: str  (load from DB)
    """
    template_str = config.get("template", "{{ query }}")
    rendered = Template(template_str).render(**inputs)
    return {
        "output": {"rendered_prompt": rendered},
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Transform (Python expression)
# ──────────────────────────────────────────────────────────────────────────────

async def transform_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    Apply simple data transformations.
    config:
        mappings: [{from: "retriever.output.documents", to: "context", transform: "join_texts"}]
    """
    node_results = inputs.get("_node_results", {})
    output: dict[str, Any] = {}

    for mapping in config.get("mappings", []):
        src_path = mapping.get("from", "")
        dst_key = mapping.get("to", "result")
        transform = mapping.get("transform", "identity")

        parts = src_path.split(".", 1)
        node_id = parts[0]
        field = parts[1] if len(parts) > 1 else ""
        nd = node_results.get(node_id, {})

        from app.services.workflow_engine import _resolve_field
        value = _resolve_field(nd, field)

        if transform == "join_texts":
            if isinstance(value, list):
                value = "\n\n".join(d.get("text", str(d)) for d in value)
        elif transform == "first":
            value = value[0] if isinstance(value, list) and value else value
        elif transform == "count":
            value = len(value) if isinstance(value, list) else 0

        output[dst_key] = value

    return {
        "output": output,
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# HTTP call
# ──────────────────────────────────────────────────────────────────────────────

async def http_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    Call an external HTTP endpoint.
    config:
        url: str
        method: GET | POST
        headers: {}
        body_template: Jinja2 string (rendered to JSON body)
    """
    url = config.get("url", "")
    method = config.get("method", "GET").upper()
    headers = config.get("headers", {})
    body_template = config.get("body_template", "")

    body = None
    if body_template:
        rendered = Template(body_template).render(**inputs)
        try:
            body = json.loads(rendered)
        except Exception:
            body = {"data": rendered}

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.request(method, url, json=body, headers=headers)
        resp.raise_for_status()
        try:
            response_data = resp.json()
        except Exception:
            response_data = {"text": resp.text}

    return {
        "output": {"response": response_data, "status_code": resp.status_code},
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Condition node (explicit branching)
# ──────────────────────────────────────────────────────────────────────────────

async def condition_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    """
    Evaluates a condition and exposes the branch result.
    Downstream nodes use depends_on conditions to route correctly.
    config:
        field: str (input field to test)
        operator: eq | gt | ...
        value: any
    """
    from app.services.workflow_engine import OPERATORS
    field = config.get("field", "query")
    operator = config.get("operator", "is_not_null")
    value = config.get("value")

    actual = inputs.get(field)
    op_fn = OPERATORS.get(operator, lambda a, b: bool(a))
    result = bool(op_fn(actual, value))

    return {
        "output": {"result": result, "branch": "true" if result else "false"},
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }


# ──────────────────────────────────────────────────────────────────────────────
# Passthrough (input / output nodes)
# ──────────────────────────────────────────────────────────────────────────────

async def passthrough_handler(config: dict, inputs: dict, ctx: Any) -> dict:
    clean = {k: v for k, v in inputs.items() if not k.startswith("_")}
    return {
        "output": clean,
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
    }
