"""
Monitoring and analytics queries.

All functions return plain dicts that are serialised directly to JSON by
FastAPI.  Queries use SQLAlchemy Core aggregation functions (``func.count``,
``func.sum``, etc.) rather than ORM-level relationships to keep aggregations
efficient.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Execution, UseCase, NodeLog, ExecutionStatus


async def get_dashboard(db: AsyncSession, period_days: int = 30) -> dict:
    """Return platform-wide execution metrics for a rolling time window.

    Runs four separate aggregate queries:

    1. Overall totals (executions, tokens, cost).
    2. Count of successful executions.
    3. Count of failed executions.
    4. Per-use-case breakdown (joined with ``UseCase``).
    5. Daily cost / execution count time-series.

    Args:
        db: Async SQLAlchemy session.
        period_days: Look-back window in calendar days (default 30).

    Returns:
        A dict with the following keys:

        * ``period_days`` — the requested window.
        * ``total_executions`` — all executions in the window.
        * ``successful_executions`` — executions with status ``success``.
        * ``failed_executions`` — executions with status ``failed``.
        * ``total_input_tokens`` — sum of input tokens across all executions.
        * ``total_output_tokens`` — sum of output tokens.
        * ``total_cost_usd`` — sum of cost in USD.
        * ``by_use_case`` — list of per-use-case aggregations.
        * ``daily_costs`` — list of ``{date, cost_usd, executions}`` dicts.
    """
    # Compute the start of the look-back window
    since = datetime.utcnow() - timedelta(days=period_days)

    # ── 1. Overall aggregation ─────────────────────────────────────────────────
    stmt = select(
        func.count(Execution.id).label("total"),
        func.sum(Execution.total_input_tokens).label("input_tokens"),
        func.sum(Execution.total_output_tokens).label("output_tokens"),
        func.sum(Execution.total_cost_usd).label("cost"),
    ).where(Execution.created_at >= since)
    row = (await db.execute(stmt)).one()

    # ── 2. Success count ───────────────────────────────────────────────────────
    success_stmt = select(func.count(Execution.id)).where(
        and_(
            Execution.created_at >= since,
            Execution.status == ExecutionStatus.success,
        )
    )
    success_count = (await db.execute(success_stmt)).scalar() or 0

    # ── 3. Failure count ───────────────────────────────────────────────────────
    failed_stmt = select(func.count(Execution.id)).where(
        and_(
            Execution.created_at >= since,
            Execution.status == ExecutionStatus.failed,
        )
    )
    failed_count = (await db.execute(failed_stmt)).scalar() or 0

    # ── 4. Per-use-case breakdown ──────────────────────────────────────────────
    # Left-outer join so that use cases with no executions are still included.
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
        .order_by(func.sum(Execution.total_cost_usd).desc())   # most expensive first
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

    # ── 5. Daily cost time-series ──────────────────────────────────────────────
    daily_stmt = (
        select(
            func.date(Execution.created_at).label("date"),
            func.count(Execution.id).label("executions"),
            func.coalesce(func.sum(Execution.total_cost_usd), 0).label("cost"),
        )
        .where(Execution.created_at >= since)
        .group_by(func.date(Execution.created_at))
        .order_by(func.date(Execution.created_at))   # ascending for charting
    )
    daily_rows = (await db.execute(daily_stmt)).all()
    daily_costs = [
        {
            "date": str(r.date),
            "cost_usd": float(r.cost or 0),
            "executions": r.executions,
        }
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
    """Return execution metrics scoped to a single use case.

    Runs two queries:

    1. Overall totals for the use case (executions, tokens, cost).
    2. Per-model token and cost breakdown (from ``NodeLog``).

    Args:
        db: Async SQLAlchemy session.
        use_case_id: UUID of the use case to report on.
        period_days: Look-back window in calendar days (default 30).

    Returns:
        A dict with the following keys:

        * ``use_case_id`` — echoed back for convenience.
        * ``period_days`` — the requested window.
        * ``total_executions`` — execution count.
        * ``total_input_tokens``, ``total_output_tokens``, ``total_cost_usd``.
        * ``by_model`` — list of ``{model, input_tokens, output_tokens,
          cost_usd}`` dicts, one per distinct model used.
    """
    since = datetime.utcnow() - timedelta(days=period_days)

    # ── 1. Use-case-level aggregation ─────────────────────────────────────────
    stmt = (
        select(
            func.count(Execution.id).label("total"),
            func.coalesce(func.sum(Execution.total_input_tokens), 0).label("input_tokens"),
            func.coalesce(func.sum(Execution.total_output_tokens), 0).label("output_tokens"),
            func.coalesce(func.sum(Execution.total_cost_usd), 0).label("cost"),
        )
        .where(
            and_(
                Execution.use_case_id == use_case_id,
                Execution.created_at >= since,
            )
        )
    )
    row = (await db.execute(stmt)).one()

    # ── 2. Model-level breakdown from node logs ────────────────────────────────
    # Join NodeLog → Execution to filter by use_case_id and date.
    # Exclude rows where model is NULL (non-LLM nodes like retrievers).
    model_stmt = (
        select(
            NodeLog.model,
            func.sum(NodeLog.input_tokens).label("input_tokens"),
            func.sum(NodeLog.output_tokens).label("output_tokens"),
            func.sum(NodeLog.cost_usd).label("cost"),
        )
        .join(Execution, NodeLog.execution_id == Execution.id)
        .where(
            and_(
                Execution.use_case_id == use_case_id,
                Execution.created_at >= since,
                NodeLog.model.isnot(None),   # skip non-LLM nodes
            )
        )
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
