"""Monitoring & analytics queries."""

from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Execution, UseCase, NodeLog, ExecutionStatus


async def get_dashboard(db: AsyncSession, period_days: int = 30) -> dict:
    since = datetime.utcnow() - timedelta(days=period_days)

    # Overall stats
    stmt = select(
        func.count(Execution.id).label("total"),
        func.sum(Execution.total_input_tokens).label("input_tokens"),
        func.sum(Execution.total_output_tokens).label("output_tokens"),
        func.sum(Execution.total_cost_usd).label("cost"),
    ).where(Execution.created_at >= since)
    row = (await db.execute(stmt)).one()

    success_stmt = select(func.count(Execution.id)).where(
        and_(Execution.created_at >= since, Execution.status == ExecutionStatus.success)
    )
    success_count = (await db.execute(success_stmt)).scalar() or 0

    failed_stmt = select(func.count(Execution.id)).where(
        and_(Execution.created_at >= since, Execution.status == ExecutionStatus.failed)
    )
    failed_count = (await db.execute(failed_stmt)).scalar() or 0

    # By use case
    uc_stmt = (
        select(
            UseCase.id,
            UseCase.name,
            func.count(Execution.id).label("executions"),
            func.coalesce(func.sum(Execution.total_input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(Execution.total_output_tokens), 0).label("output_tokens"),
            func.coalesce(func.sum(Execution.total_cost_usd), 0).label("cost"),
        )
        .join(Execution, Execution.use_case_id == UseCase.id, isouter=True)
        .where(Execution.created_at >= since)
        .group_by(UseCase.id, UseCase.name)
        .order_by(func.sum(Execution.total_cost_usd).desc())
    )
    uc_rows = (await db.execute(uc_stmt)).all()

    by_use_case = [
        {
            "use_case_id": r.id,
            "use_case_name": r.name,
            "total_executions": r.executions,
            "total_input_tokens": int(r.input_tokens or 0),
            "total_output_tokens": int(r.output_tokens or 0),
            "total_cost_usd": float(r.cost or 0),
        }
        for r in uc_rows
    ]

    # Daily costs (last N days)
    daily_stmt = (
        select(
            func.date(Execution.created_at).label("date"),
            func.count(Execution.id).label("executions"),
            func.coalesce(func.sum(Execution.total_cost_usd), 0).label("cost"),
        )
        .where(Execution.created_at >= since)
        .group_by(func.date(Execution.created_at))
        .order_by(func.date(Execution.created_at))
    )
    daily_rows = (await db.execute(daily_stmt)).all()
    daily_costs = [
        {"date": str(r.date), "cost_usd": float(r.cost or 0), "executions": r.executions}
        for r in daily_rows
    ]

    return {
        "period_days": period_days,
        "total_executions": row.total or 0,
        "successful_executions": success_count,
        "failed_executions": failed_count,
        "total_input_tokens": int(row.input_tokens or 0),
        "total_output_tokens": int(row.output_tokens or 0),
        "total_cost_usd": float(row.cost or 0),
        "by_use_case": by_use_case,
        "daily_costs": daily_costs,
    }


async def get_use_case_stats(db: AsyncSession, use_case_id: str, period_days: int = 30) -> dict:
    since = datetime.utcnow() - timedelta(days=period_days)
    stmt = (
        select(
            func.count(Execution.id).label("total"),
            func.coalesce(func.sum(Execution.total_input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(Execution.total_output_tokens), 0).label("output_tokens"),
            func.coalesce(func.sum(Execution.total_cost_usd), 0).label("cost"),
        )
        .where(and_(Execution.use_case_id == use_case_id, Execution.created_at >= since))
    )
    row = (await db.execute(stmt)).one()

    # Model usage breakdown
    model_stmt = (
        select(
            NodeLog.model,
            func.sum(NodeLog.input_tokens).label("input_tokens"),
            func.sum(NodeLog.output_tokens).label("output_tokens"),
            func.sum(NodeLog.cost_usd).label("cost"),
        )
        .join(Execution, NodeLog.execution_id == Execution.id)
        .where(and_(Execution.use_case_id == use_case_id, Execution.created_at >= since, NodeLog.model.isnot(None)))
        .group_by(NodeLog.model)
    )
    model_rows = (await db.execute(model_stmt)).all()

    return {
        "use_case_id": use_case_id,
        "period_days": period_days,
        "total_executions": row.total or 0,
        "total_input_tokens": int(row.input_tokens or 0),
        "total_output_tokens": int(row.output_tokens or 0),
        "total_cost_usd": float(row.cost or 0),
        "by_model": [
            {
                "model": r.model,
                "input_tokens": int(r.input_tokens or 0),
                "output_tokens": int(r.output_tokens or 0),
                "cost_usd": float(r.cost or 0),
            }
            for r in model_rows
        ],
    }
