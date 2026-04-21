"""
Execution router — trigger workflow runs and query their results.

Workflow execution is asynchronous: the POST endpoint creates an
``Execution`` record in ``pending`` state, schedules the actual run as a
FastAPI ``BackgroundTask``, and returns immediately (HTTP 202).
The background task updates the record to ``running`` → ``success`` or
``failed`` as the workflow progresses.
"""

import uuid
from datetime import datetime

import structlog as _structlog
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db, AsyncSessionLocal
from app.models.models import Execution, Workflow, NodeLog, ExecutionStatus
from app.schemas.schemas import ExecutionCreate, ExecutionOut, ExecutionSummary, WorkflowDefinition
from app.services.workflow_engine import WorkflowEngine

router = APIRouter(prefix="/use-cases/{uc_id}/workflows/{wf_id}/executions", tags=["Executions"])

# Module-level engine instance (stateless, safe to share across requests)
engine = WorkflowEngine()

# Dedicated logger for background task events (separate namespace for easy filtering)
_bg_logger = _structlog.get_logger("executions.bg")


# ── Background task helpers ────────────────────────────────────────────────────

async def _persist_failure(execution_id: str, error: str) -> None:
    """Open a fresh DB session and mark an execution as failed.

    Called from within ``_run_workflow_bg`` error handlers.  Uses its own
    session so that a prior session's uncommitted transaction does not
    interfere with the failure update.

    Args:
        execution_id: UUID of the execution record to update.
        error: Human-readable error message to store on the record.
    """
    try:
        async with AsyncSessionLocal() as err_db:
            ex = await err_db.get(Execution, execution_id)
            if ex:
                ex.status = ExecutionStatus.failed
                ex.error = error
                ex.completed_at = datetime.utcnow()
                await err_db.commit()
    except Exception as db_err:
        # Last-resort log — nothing else we can do if the DB itself is down
        _bg_logger.error(
            "failed_to_persist_failure",
            execution_id=execution_id,
            db_error=str(db_err),
        )


async def _run_workflow_bg(execution_id: str, workflow_def: dict, inputs: dict) -> None:
    """Execute a workflow in the background and persist the result.

    Opens its own database session (independent of the HTTP request
    session that has already been closed).  Two layers of error handling
    ensure the execution status is always moved out of ``pending``:

    * **Inner** ``try/except`` — catches workflow-level errors after the
      session is open (e.g. a node handler raising, DB write failing).
    * **Outer** ``try/except`` — catches any error that prevents the
      session from opening at all (e.g. SQLite file lock on Windows).

    The ``running`` status is committed *before* calling the engine so that
    polling clients can observe the transition from ``pending``.

    Args:
        execution_id: UUID of the pre-created ``Execution`` record.
        workflow_def: Serialised workflow definition dict (from
            ``Workflow.definition``).
        inputs: User-supplied input values for the workflow run.
    """
    _bg_logger.info("bg_task_started", execution_id=execution_id)
    try:
        async with AsyncSessionLocal() as db:
            try:
                # ── Load the execution record ──────────────────────────────
                execution = await db.get(Execution, execution_id)
                if not execution:
                    _bg_logger.warning("execution_not_found", execution_id=execution_id)
                    return

                # ── Mark as running and COMMIT immediately ─────────────────
                # Using commit() (not flush()) ensures the status change is
                # visible to other sessions polling for progress.
                execution.status = ExecutionStatus.running
                execution.started_at = datetime.utcnow()
                await db.commit()

                # ── Run the workflow DAG ───────────────────────────────────
                wf_def = WorkflowDefinition(**workflow_def)
                result = await engine.run(wf_def, inputs)

                # ── Persist the final outcome ──────────────────────────────
                execution.status = (
                    ExecutionStatus.success
                    if result["status"] == "success"
                    else ExecutionStatus.failed
                )
                execution.outputs = result["outputs"]
                execution.total_input_tokens = result["total_input_tokens"]
                execution.total_output_tokens = result["total_output_tokens"]
                execution.total_cost_usd = result["total_cost_usd"]
                execution.completed_at = datetime.utcnow()
                execution.duration_ms = int(
                    (execution.completed_at - execution.started_at).total_seconds() * 1000
                )

                # ── Persist per-node execution logs ────────────────────────
                for node_log in result["node_logs"]:
                    # Strip internal keys (prefixed with "_") from stored inputs
                    clean_inputs = {
                        k: v
                        for k, v in (node_log.inputs or {}).items()
                        if not k.startswith("_")
                    }
                    log = NodeLog(
                        id=node_log.id,
                        execution_id=execution_id,
                        node_id=node_log.node_id,
                        node_type=node_log.node_type,
                        status=node_log.status,
                        inputs=clean_inputs,
                        outputs=node_log.outputs,
                        error=node_log.error,
                        model=node_log.model,
                        input_tokens=node_log.input_tokens,
                        output_tokens=node_log.output_tokens,
                        cost_usd=node_log.cost_usd,
                        duration_ms=node_log.duration_ms,
                        started_at=node_log.started_at,
                        completed_at=node_log.completed_at,
                    )
                    db.add(log)

                await db.commit()
                _bg_logger.info(
                    "bg_task_completed",
                    execution_id=execution_id,
                    status=result["status"],
                )

            except Exception as inner_exc:
                # Workflow-level error — log it and mark the execution failed
                _bg_logger.exception(
                    "bg_task_inner_error",
                    execution_id=execution_id,
                    error=str(inner_exc),
                )
                await _persist_failure(execution_id, str(inner_exc))

    except Exception as outer_exc:
        # DB connection error or any failure before/after the inner try block
        _bg_logger.exception(
            "bg_task_outer_error",
            execution_id=execution_id,
            error=str(outer_exc),
        )
        await _persist_failure(execution_id, f"[bg-task setup error] {outer_exc}")


# ── API endpoints ──────────────────────────────────────────────────────────────

@router.post("/", response_model=ExecutionOut, status_code=202)
async def run_workflow(
    uc_id: str,
    wf_id: str,
    payload: ExecutionCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Trigger a new workflow execution (non-blocking).

    Creates an ``Execution`` record in ``pending`` state and schedules the
    actual run as a background task.  Returns the pending record immediately
    with HTTP 202 Accepted.  Clients should poll the ``GET /{exec_id}``
    endpoint to track progress.

    Args:
        uc_id: UUID of the parent use case.
        wf_id: UUID of the workflow to run.
        payload: Execution request containing optional ``inputs`` dict.
        background_tasks: FastAPI background-task queue.
        db: Async database session (injected by FastAPI).

    Returns:
        The newly created :class:`ExecutionOut` in ``pending`` status.

    Raises:
        HTTPException: 404 if the workflow is not found or does not belong
            to the specified use case.
    """
    # Verify the workflow exists and belongs to the given use case
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Create the execution record in pending state
    execution = Execution(
        id=str(uuid.uuid4()),
        workflow_id=wf_id,
        use_case_id=uc_id,
        status=ExecutionStatus.pending,
        inputs=payload.inputs,
    )
    db.add(execution)
    await db.flush()   # obtain the ID before the background task runs

    # Schedule the async workflow run — passes the definition dict by value
    # so the background task is not affected by later session state changes.
    background_tasks.add_task(
        _run_workflow_bg,
        execution.id,
        wf.definition,
        payload.inputs,
    )

    # Re-query with eager-loaded node_logs so the serialiser doesn't lazy-load
    result = await db.execute(
        select(Execution)
        .where(Execution.id == execution.id)
        .options(selectinload(Execution.node_logs))
    )
    return result.scalar_one()


@router.get("/", response_model=list[ExecutionSummary])
async def list_executions(
    uc_id: str,
    wf_id: str,
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List executions for a workflow, ordered newest-first.

    Args:
        uc_id: UUID of the parent use case (unused in query but part of URL).
        wf_id: UUID of the workflow whose executions to list.
        skip: Pagination offset.
        limit: Maximum number of records to return.
        db: Async database session (injected by FastAPI).

    Returns:
        A list of lightweight :class:`ExecutionSummary` objects (no node logs).
    """
    stmt = (
        select(Execution)
        .where(Execution.workflow_id == wf_id)
        .offset(skip)
        .limit(limit)
        .order_by(Execution.created_at.desc())
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{exec_id}", response_model=ExecutionOut)
async def get_execution(
    uc_id: str,
    wf_id: str,
    exec_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve a single execution with full node-level logs.

    Args:
        uc_id: UUID of the parent use case (unused in query but part of URL).
        wf_id: UUID of the workflow this execution belongs to.
        exec_id: UUID of the execution to retrieve.
        db: Async database session (injected by FastAPI).

    Returns:
        The :class:`ExecutionOut` including the ``node_logs`` list.

    Raises:
        HTTPException: 404 if the execution does not exist or belongs to a
            different workflow.
    """
    # Eager-load node_logs in the same query to avoid N+1 selects
    stmt = (
        select(Execution)
        .where(Execution.id == exec_id)
        .options(selectinload(Execution.node_logs))
    )
    result = await db.execute(stmt)
    ex = result.scalar_one_or_none()

    # Validate both existence and workflow ownership
    if not ex or ex.workflow_id != wf_id:
        raise HTTPException(status_code=404, detail="Execution not found")
    return ex
