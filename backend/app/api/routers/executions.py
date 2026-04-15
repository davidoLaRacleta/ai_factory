from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from datetime import datetime
import uuid

from app.core.database import get_db, AsyncSessionLocal
from app.models.models import Execution, Workflow, NodeLog, ExecutionStatus
from app.schemas.schemas import ExecutionCreate, ExecutionOut, ExecutionSummary, WorkflowDefinition
from app.services.workflow_engine import WorkflowEngine

router = APIRouter(prefix="/use-cases/{uc_id}/workflows/{wf_id}/executions", tags=["Executions"])
engine = WorkflowEngine()


import structlog as _structlog
_bg_logger = _structlog.get_logger("executions.bg")


async def _persist_failure(execution_id: str, error: str) -> None:
    """Open a fresh session and mark the execution as failed."""
    try:
        async with AsyncSessionLocal() as err_db:
            ex = await err_db.get(Execution, execution_id)
            if ex:
                ex.status = ExecutionStatus.failed
                ex.error = error
                ex.completed_at = datetime.utcnow()
                await err_db.commit()
    except Exception as db_err:
        # Last-resort log — nothing else we can do at this point
        _bg_logger.error("failed_to_persist_failure", execution_id=execution_id, db_error=str(db_err))


async def _run_workflow_bg(execution_id: str, workflow_def: dict, inputs: dict):
    """
    Background task: run a workflow and persist the result.

    Wrapped in an outer try/except so that any error (including DB
    connection failures) is logged and the execution is marked failed
    instead of staying stuck in 'pending' forever.
    """
    _bg_logger.info("bg_task_started", execution_id=execution_id)
    try:
        async with AsyncSessionLocal() as db:
            try:
                execution = await db.get(Execution, execution_id)
                if not execution:
                    _bg_logger.warning("execution_not_found", execution_id=execution_id)
                    return

                # Mark as running and COMMIT immediately so the status is
                # visible to other sessions (important for SQLite on Windows
                # where locks are exclusive and flush() is not enough).
                execution.status = ExecutionStatus.running
                execution.started_at = datetime.utcnow()
                await db.commit()

                wf_def = WorkflowDefinition(**workflow_def)
                result = await engine.run(wf_def, inputs)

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

                # Persist per-node logs
                for node_log in result["node_logs"]:
                    log = NodeLog(
                        id=node_log.id,
                        execution_id=execution_id,
                        node_id=node_log.node_id,
                        node_type=node_log.node_type,
                        status=node_log.status,
                        inputs={k: v for k, v in (node_log.inputs or {}).items() if not k.startswith("_")},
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
                _bg_logger.info("bg_task_completed", execution_id=execution_id, status=result["status"])

            except Exception as inner_exc:
                # Workflow-level error: try to persist the failure status
                _bg_logger.exception("bg_task_inner_error", execution_id=execution_id, error=str(inner_exc))
                await _persist_failure(execution_id, str(inner_exc))

    except Exception as outer_exc:
        # DB connection error or any failure before/after the inner try block
        _bg_logger.exception("bg_task_outer_error", execution_id=execution_id, error=str(outer_exc))
        await _persist_failure(execution_id, f"[bg-task setup error] {outer_exc}")


@router.post("/", response_model=ExecutionOut, status_code=202)
async def run_workflow(
    uc_id: str,
    wf_id: str,
    payload: ExecutionCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")

    execution = Execution(
        id=str(uuid.uuid4()),
        workflow_id=wf_id,
        use_case_id=uc_id,
        status=ExecutionStatus.pending,
        inputs=payload.inputs,
    )
    db.add(execution)
    await db.flush()

    background_tasks.add_task(
        _run_workflow_bg,
        execution.id,
        wf.definition,
        payload.inputs,
    )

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
async def get_execution(uc_id: str, wf_id: str, exec_id: str, db: AsyncSession = Depends(get_db)):
    stmt = (
        select(Execution)
        .where(Execution.id == exec_id)
        .options(selectinload(Execution.node_logs))
    )
    result = await db.execute(stmt)
    ex = result.scalar_one_or_none()
    if not ex or ex.workflow_id != wf_id:
        raise HTTPException(status_code=404, detail="Execution not found")
    return ex
