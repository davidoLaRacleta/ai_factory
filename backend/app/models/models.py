"""SQLAlchemy ORM models for the GenAI Platform."""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    String, Text, Integer, Float, Boolean, DateTime,
    ForeignKey, JSON, Enum as SAEnum
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
import enum


# ──────────────────────────────────────────────────────────────────────────────
# Enumerations
# ──────────────────────────────────────────────────────────────────────────────

class UseCaseStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"
    archived = "archived"


class WorkflowStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    deprecated = "deprecated"


class ExecutionStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    success = "success"
    failed = "failed"
    cancelled = "cancelled"


class NodeType(str, enum.Enum):
    llm = "llm"
    retriever = "retriever"
    query_expansion = "query_expansion"
    reranker = "reranker"
    prompt = "prompt"
    condition = "condition"
    transform = "transform"
    input = "input"
    output = "output"
    http = "http"
    code = "code"


# ──────────────────────────────────────────────────────────────────────────────
# User & access
# ──────────────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    use_cases: Mapped[list["UseCase"]] = relationship(back_populates="owner")


# ──────────────────────────────────────────────────────────────────────────────
# Use Cases
# ──────────────────────────────────────────────────────────────────────────────

class UseCase(Base):
    __tablename__ = "use_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    client: Mapped[Optional[str]] = mapped_column(String(255))
    project: Mapped[Optional[str]] = mapped_column(String(255))
    tags: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    status: Mapped[UseCaseStatus] = mapped_column(
        SAEnum(UseCaseStatus), default=UseCaseStatus.active
    )
    owner_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"))
    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    owner: Mapped[Optional["User"]] = relationship(back_populates="use_cases")
    workflows: Mapped[list["Workflow"]] = relationship(back_populates="use_case", cascade="all, delete-orphan")
    executions: Mapped[list["Execution"]] = relationship(back_populates="use_case")


# ──────────────────────────────────────────────────────────────────────────────
# Prompts
# ──────────────────────────────────────────────────────────────────────────────

class Prompt(Base):
    __tablename__ = "prompts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    template: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[Optional[list]] = mapped_column(JSON, default=list)  # list of variable names
    version: Mapped[int] = mapped_column(Integer, default=1)
    tags: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ──────────────────────────────────────────────────────────────────────────────
# Connectors (LLM / data storage)
# ──────────────────────────────────────────────────────────────────────────────

class Connector(Base):
    __tablename__ = "connectors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)   # llm | vector_store | storage
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # anthropic | openai | opensearch | s3 …
    config: Mapped[dict] = mapped_column(JSON, default=dict)         # non-secret config
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# ──────────────────────────────────────────────────────────────────────────────
# Workflows
# ──────────────────────────────────────────────────────────────────────────────

class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    use_case_id: Mapped[str] = mapped_column(ForeignKey("use_cases.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(20), default="1.0.0")
    status: Mapped[WorkflowStatus] = mapped_column(
        SAEnum(WorkflowStatus), default=WorkflowStatus.draft
    )
    # Full workflow definition stored as JSON (parsed from YAML on upload)
    definition: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    yaml_source: Mapped[Optional[str]] = mapped_column(Text)   # raw YAML for display/edit
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    use_case: Mapped["UseCase"] = relationship(back_populates="workflows")
    executions: Mapped[list["Execution"]] = relationship(back_populates="workflow", cascade="all, delete-orphan")


# ──────────────────────────────────────────────────────────────────────────────
# Executions & monitoring
# ──────────────────────────────────────────────────────────────────────────────

class Execution(Base):
    __tablename__ = "executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    workflow_id: Mapped[str] = mapped_column(ForeignKey("workflows.id"), nullable=False)
    use_case_id: Mapped[str] = mapped_column(ForeignKey("use_cases.id"), nullable=False)
    status: Mapped[ExecutionStatus] = mapped_column(
        SAEnum(ExecutionStatus), default=ExecutionStatus.pending
    )
    inputs: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    outputs: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    error: Mapped[Optional[str]] = mapped_column(Text)

    # Aggregated token / cost metrics
    total_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    workflow: Mapped["Workflow"] = relationship(back_populates="executions")
    use_case: Mapped["UseCase"] = relationship(back_populates="executions")
    node_logs: Mapped[list["NodeLog"]] = relationship(back_populates="execution", cascade="all, delete-orphan")


class NodeLog(Base):
    """Per-node execution log with token tracking."""
    __tablename__ = "node_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    execution_id: Mapped[str] = mapped_column(ForeignKey("executions.id"), nullable=False)
    node_id: Mapped[str] = mapped_column(String(100), nullable=False)
    node_type: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20))   # success | failed | skipped
    inputs: Mapped[Optional[dict]] = mapped_column(JSON)
    outputs: Mapped[Optional[dict]] = mapped_column(JSON)
    error: Mapped[Optional[str]] = mapped_column(Text)

    model: Mapped[Optional[str]] = mapped_column(String(100))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    execution: Mapped["Execution"] = relationship(back_populates="node_logs")
