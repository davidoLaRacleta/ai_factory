"""Pydantic v2 schemas (request / response DTOs)."""

from __future__ import annotations
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field


# ──────────────────────────────────────────────────────────────────────────────
# Auth
# ──────────────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str
    full_name: Optional[str] = None


class UserOut(BaseModel):
    id: str
    email: str
    username: str
    full_name: Optional[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    username: str
    password: str


# ──────────────────────────────────────────────────────────────────────────────
# Use Cases
# ──────────────────────────────────────────────────────────────────────────────

class UseCaseCreate(BaseModel):
    name: str
    description: Optional[str] = None
    client: Optional[str] = None
    project: Optional[str] = None
    tags: list[str] = []
    metadata_: dict[str, Any] = Field(default_factory=dict, alias="metadata")

    model_config = {"populate_by_name": True}


class UseCaseUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    client: Optional[str] = None
    project: Optional[str] = None
    tags: Optional[list[str]] = None
    status: Optional[str] = None
    metadata_: Optional[dict[str, Any]] = Field(default=None, alias="metadata")

    model_config = {"populate_by_name": True}


class UseCaseOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    client: Optional[str]
    project: Optional[str]
    tags: list[str]
    status: str
    owner_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────────────────────────────────────
# Workflow node / condition schema (used inside workflow definitions)
# ──────────────────────────────────────────────────────────────────────────────

class ConditionRule(BaseModel):
    """A single condition evaluated against a node's output or status."""
    node_id: str
    field: str                        # dot-path e.g. "output.documents" or "status"
    operator: str                     # eq | ne | gt | lt | gte | lte | contains | length_gt | length_eq
    value: Any


class NodeDependency(BaseModel):
    node_id: str
    conditions: list[ConditionRule] = []
    condition_logic: str = "AND"      # AND | OR


class WorkflowNodeDef(BaseModel):
    id: str
    type: str                         # llm | retriever | query_expansion | ...
    label: Optional[str] = None
    config: dict[str, Any] = {}
    depends_on: list[NodeDependency] = []
    position: Optional[dict] = None   # {x, y} for graph UI


class WorkflowEdgeDef(BaseModel):
    from_node: str = Field(alias="from")
    to_node: str = Field(alias="to")
    label: Optional[str] = None

    model_config = {"populate_by_name": True}


class WorkflowDefinition(BaseModel):
    name: str
    description: Optional[str] = None
    version: str = "1.0.0"
    nodes: list[WorkflowNodeDef]
    edges: list[WorkflowEdgeDef] = []
    global_config: dict[str, Any] = {}


# ──────────────────────────────────────────────────────────────────────────────
# Workflows
# ──────────────────────────────────────────────────────────────────────────────

class WorkflowCreate(BaseModel):
    name: str
    description: Optional[str] = None
    yaml_source: Optional[str] = None
    definition: Optional[dict] = None  # JSON directly if not using YAML


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    yaml_source: Optional[str] = None
    definition: Optional[dict] = None


class WorkflowOut(BaseModel):
    id: str
    use_case_id: str
    name: str
    description: Optional[str]
    version: str
    status: str
    definition: dict
    yaml_source: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────────────────────────────────────
# Executions
# ──────────────────────────────────────────────────────────────────────────────

class ExecutionCreate(BaseModel):
    inputs: dict[str, Any] = {}


class NodeLogOut(BaseModel):
    id: str
    node_id: str
    node_type: str
    status: str
    inputs: Optional[dict]
    outputs: Optional[dict]
    error: Optional[str]
    model: Optional[str]
    input_tokens: int
    output_tokens: int
    cost_usd: float
    duration_ms: Optional[int]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ExecutionSummary(BaseModel):
    """Lightweight execution row — no node logs."""
    id: str
    workflow_id: str
    use_case_id: str
    status: str
    inputs: Optional[dict]
    outputs: Optional[dict]
    error: Optional[str]
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    duration_ms: Optional[int]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class ExecutionOut(ExecutionSummary):
    """Full execution with per-node logs."""
    node_logs: list[NodeLogOut] = []


# ──────────────────────────────────────────────────────────────────────────────
# Prompts
# ──────────────────────────────────────────────────────────────────────────────

class PromptCreate(BaseModel):
    name: str
    description: Optional[str] = None
    template: str
    variables: list[str] = []
    tags: list[str] = []


class PromptUpdate(BaseModel):
    description: Optional[str] = None
    template: Optional[str] = None
    variables: Optional[list[str]] = None
    tags: Optional[list[str]] = None


class PromptOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    template: str
    variables: list[str]
    version: int
    tags: list[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────────────────────────────────────
# Monitoring
# ──────────────────────────────────────────────────────────────────────────────

class TokenUsageSummary(BaseModel):
    use_case_id: str
    use_case_name: str
    total_executions: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float


class MonitoringDashboard(BaseModel):
    period_days: int
    total_executions: int
    successful_executions: int
    failed_executions: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    by_use_case: list[TokenUsageSummary]
    daily_costs: list[dict]           # [{date, cost_usd, executions}]


# ──────────────────────────────────────────────────────────────────────────────
# Connectors
# ──────────────────────────────────────────────────────────────────────────────

class ConnectorCreate(BaseModel):
    name: str
    type: str       # llm | vector_store | storage
    provider: str
    config: dict[str, Any] = {}


class ConnectorOut(BaseModel):
    id: str
    name: str
    type: str
    provider: str
    config: dict
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
