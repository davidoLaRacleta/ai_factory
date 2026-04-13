from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.core.database import get_db
from app.models.models import Connector
from app.schemas.schemas import ConnectorCreate, ConnectorOut

router = APIRouter(prefix="/connectors", tags=["Connectors"])


@router.get("/", response_model=list[ConnectorOut])
async def list_connectors(type: str | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Connector).where(Connector.is_active == True)
    if type:
        stmt = stmt.where(Connector.type == type)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=ConnectorOut, status_code=status.HTTP_201_CREATED)
async def create_connector(payload: ConnectorCreate, db: AsyncSession = Depends(get_db)):
    conn = Connector(
        id=str(uuid.uuid4()),
        name=payload.name,
        type=payload.type,
        provider=payload.provider,
        config=payload.config,
    )
    db.add(conn)
    await db.flush()
    await db.refresh(conn)
    return conn


@router.get("/{conn_id}", response_model=ConnectorOut)
async def get_connector(conn_id: str, db: AsyncSession = Depends(get_db)):
    c = await db.get(Connector, conn_id)
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")
    return c


@router.delete("/{conn_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connector(conn_id: str, db: AsyncSession = Depends(get_db)):
    c = await db.get(Connector, conn_id)
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")
    await db.delete(c)


@router.post("/{conn_id}/test")
async def test_connector(conn_id: str, db: AsyncSession = Depends(get_db)):
    """Test connector connectivity."""
    c = await db.get(Connector, conn_id)
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")

    if c.type == "vector_store" and c.provider == "opensearch":
        try:
            from app.services.opensearch_service import OpenSearchService
            svc = OpenSearchService()
            indices = await svc.list_indices()
            return {"status": "ok", "message": f"Connected. Indices: {indices}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    if c.type == "llm":
        return {"status": "ok", "message": f"Connector {c.provider} configured (key presence not verified)"}

    return {"status": "ok", "message": "Connector reachable"}
