from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.monitoring_service import get_dashboard, get_use_case_stats

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


@router.get("/dashboard")
async def dashboard(period_days: int = 30, db: AsyncSession = Depends(get_db)):
    return await get_dashboard(db, period_days)


@router.get("/use-cases/{uc_id}")
async def use_case_monitoring(uc_id: str, period_days: int = 30, db: AsyncSession = Depends(get_db)):
    return await get_use_case_stats(db, uc_id, period_days)
