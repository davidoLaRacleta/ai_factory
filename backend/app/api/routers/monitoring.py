"""
Monitoring router — platform-wide and per-use-case analytics dashboards.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.monitoring_service import get_dashboard, get_use_case_stats

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


@router.get("/dashboard")
async def dashboard(period_days: int = 30, db: AsyncSession = Depends(get_db)):
    """Return platform-wide execution metrics for the given period.

    Aggregates token consumption, cost, success/failure counts, and a daily
    cost time-series across all use cases.

    Args:
        period_days: Number of calendar days to include in the look-back
            window (default 30).
        db: Async database session (injected by FastAPI).

    Returns:
        A dict with keys ``total_executions``, ``total_cost_usd``,
        ``by_use_case``, ``daily_costs``, and token totals.
    """
    return await get_dashboard(db, period_days)


@router.get("/use-cases/{uc_id}")
async def use_case_monitoring(
    uc_id: str,
    period_days: int = 30,
    db: AsyncSession = Depends(get_db),
):
    """Return execution metrics scoped to a single use case.

    Args:
        uc_id: UUID of the use case to report on.
        period_days: Number of calendar days to include in the look-back
            window (default 30).
        db: Async database session (injected by FastAPI).

    Returns:
        A dict with aggregated token counts, cost, and a ``by_model``
        breakdown for the requested use case.
    """
    return await get_use_case_stats(db, uc_id, period_days)
