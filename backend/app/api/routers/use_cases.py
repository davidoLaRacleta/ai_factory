"""
Use-case CRUD router.

A use case is the top-level organisational unit that groups workflows,
executions, and monitoring metrics together for a client project.
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import UseCase, Execution
from app.schemas.schemas import UseCaseCreate, UseCaseUpdate, UseCaseOut

router = APIRouter(prefix="/use-cases", tags=["Use Cases"])


@router.get("/", response_model=list[UseCaseOut])
async def list_use_cases(
    skip: int = 0,
    limit: int = 50,
    client: str | None = None,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """List all use cases, with optional filtering by client or status.

    Results are ordered by most-recently updated first.

    Args:
        skip: Number of records to skip (for pagination).
        limit: Maximum number of records to return.
        client: If provided, only return use cases for this client name.
        status: If provided, only return use cases with this status string.
        db: Async database session (injected by FastAPI).

    Returns:
        A list of :class:`UseCaseOut` objects (may be empty).
    """
    stmt = select(UseCase).offset(skip).limit(limit).order_by(UseCase.updated_at.desc())

    # Apply optional filters
    if client:
        stmt = stmt.where(UseCase.client == client)
    if status:
        stmt = stmt.where(UseCase.status == status)

    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=UseCaseOut, status_code=status.HTTP_201_CREATED)
async def create_use_case(payload: UseCaseCreate, db: AsyncSession = Depends(get_db)):
    """Create a new use case.

    Args:
        payload: Use-case creation data (name, description, client, project,
            tags, metadata).
        db: Async database session (injected by FastAPI).

    Returns:
        The newly created :class:`UseCaseOut` with server-assigned fields
        (id, created_at, updated_at).
    """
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

    # flush → INSERT reaches the DB; refresh → pulls back generated defaults
    await db.flush()
    await db.refresh(uc)
    return uc


@router.get("/{uc_id}", response_model=UseCaseOut)
async def get_use_case(uc_id: str, db: AsyncSession = Depends(get_db)):
    """Retrieve a single use case by its ID.

    Args:
        uc_id: UUID of the use case.
        db: Async database session (injected by FastAPI).

    Returns:
        The :class:`UseCaseOut` for the requested use case.

    Raises:
        HTTPException: 404 if no use case with ``uc_id`` exists.
    """
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")
    return uc


@router.patch("/{uc_id}", response_model=UseCaseOut)
async def update_use_case(uc_id: str, payload: UseCaseUpdate, db: AsyncSession = Depends(get_db)):
    """Partially update a use case.

    Only fields that are explicitly provided in the request body are
    changed; omitted fields retain their current values.

    Args:
        uc_id: UUID of the use case to update.
        payload: Partial update data.  ``None`` values are excluded.
        db: Async database session (injected by FastAPI).

    Returns:
        The updated :class:`UseCaseOut`.

    Raises:
        HTTPException: 404 if no use case with ``uc_id`` exists.
    """
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")

    # Apply only the fields that were included in the request body
    data = payload.model_dump(exclude_none=True, by_alias=False)
    for k, v in data.items():
        setattr(uc, k, v)

    # Stamp the update timestamp manually (SQLAlchemy won't do it on PATCH)
    uc.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(uc)
    return uc


@router.delete("/{uc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_use_case(uc_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a use case and all its associated data.

    The cascade behaviour (workflows, executions, logs) is determined by
    the SQLAlchemy relationship configuration on the model.

    Args:
        uc_id: UUID of the use case to delete.
        db: Async database session (injected by FastAPI).

    Raises:
        HTTPException: 404 if no use case with ``uc_id`` exists.
    """
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")
    await db.delete(uc)
    # The session commit (and thus the DELETE) happens in get_db's finally block


@router.get("/{uc_id}/stats")
async def use_case_stats(uc_id: str, period_days: int = 30, db: AsyncSession = Depends(get_db)):
    """Return aggregated execution statistics for a specific use case.

    Delegates to the monitoring service which aggregates token usage, cost,
    and per-model breakdowns over the requested look-back period.

    Args:
        uc_id: UUID of the use case.
        period_days: Number of calendar days to include in the aggregation
            window (default 30).
        db: Async database session (injected by FastAPI).

    Returns:
        A dict with ``total_executions``, ``total_cost_usd``, token counts,
        and a ``by_model`` breakdown list.
    """
    # Lazy import to avoid circular dependencies at module load time
    from app.services.monitoring_service import get_use_case_stats
    return await get_use_case_stats(db, uc_id, period_days)
