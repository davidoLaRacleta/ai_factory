from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.core.database import get_db
from app.models.models import UseCase, Execution
from app.schemas.schemas import UseCaseCreate, UseCaseUpdate, UseCaseOut
import uuid

router = APIRouter(prefix="/use-cases", tags=["Use Cases"])


@router.get("/", response_model=list[UseCaseOut])
async def list_use_cases(
    skip: int = 0,
    limit: int = 50,
    client: str | None = None,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(UseCase).offset(skip).limit(limit).order_by(UseCase.updated_at.desc())
    if client:
        stmt = stmt.where(UseCase.client == client)
    if status:
        stmt = stmt.where(UseCase.status == status)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=UseCaseOut, status_code=status.HTTP_201_CREATED)
async def create_use_case(payload: UseCaseCreate, db: AsyncSession = Depends(get_db)):
    uc = UseCase(
        id=str(uuid.uuid4()),
        name=payload.name,
        description=payload.description,
        client=payload.client,
        project=payload.project,
        tags=payload.tags,
        metadata_=payload.metadata_,
    )
    db.add(uc)
    await db.flush()
    await db.refresh(uc)
    return uc


@router.get("/{uc_id}", response_model=UseCaseOut)
async def get_use_case(uc_id: str, db: AsyncSession = Depends(get_db)):
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")
    return uc


@router.patch("/{uc_id}", response_model=UseCaseOut)
async def update_use_case(uc_id: str, payload: UseCaseUpdate, db: AsyncSession = Depends(get_db)):
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")
    data = payload.model_dump(exclude_none=True, by_alias=False)
    for k, v in data.items():
        setattr(uc, k, v)
    uc.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(uc)
    return uc


@router.delete("/{uc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_use_case(uc_id: str, db: AsyncSession = Depends(get_db)):
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")
    await db.delete(uc)


@router.get("/{uc_id}/stats")
async def use_case_stats(uc_id: str, period_days: int = 30, db: AsyncSession = Depends(get_db)):
    from app.services.monitoring_service import get_use_case_stats
    return await get_use_case_stats(db, uc_id, period_days)
