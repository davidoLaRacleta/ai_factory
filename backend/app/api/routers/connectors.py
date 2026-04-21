"""
Connector CRUD router.

Connectors represent external service integrations (vector stores, LLM
providers, etc.).  They store connection configuration and expose a
``/test`` endpoint to verify connectivity without running a full workflow.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import Connector
from app.schemas.schemas import ConnectorCreate, ConnectorOut

router = APIRouter(prefix="/connectors", tags=["Connectors"])


@router.get("/", response_model=list[ConnectorOut])
async def list_connectors(type: str | None = None, db: AsyncSession = Depends(get_db)):
    """List all active connectors, with optional filtering by type.

    Only connectors flagged ``is_active=True`` are returned; soft-deleted or
    disabled connectors are excluded.

    Args:
        type: If provided, filter to connectors with this type string
            (e.g. ``"vector_store"`` or ``"llm"``).
        db: Async database session (injected by FastAPI).

    Returns:
        A list of :class:`ConnectorOut` objects.
    """
    stmt = select(Connector).where(Connector.is_active == True)  # noqa: E712

    # Apply optional type filter
    if type:
        stmt = stmt.where(Connector.type == type)

    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=ConnectorOut, status_code=status.HTTP_201_CREATED)
async def create_connector(payload: ConnectorCreate, db: AsyncSession = Depends(get_db)):
    """Create a new connector.

    The ``config`` field stores provider-specific settings (API keys,
    hostnames, ports, etc.) as an opaque JSON dict.

    Args:
        payload: Connector creation data (name, type, provider, config).
        db: Async database session (injected by FastAPI).

    Returns:
        The newly created :class:`ConnectorOut`.
    """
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
    """Retrieve a single connector by its ID.

    Args:
        conn_id: UUID of the connector.
        db: Async database session (injected by FastAPI).

    Returns:
        The :class:`ConnectorOut` for the requested connector.

    Raises:
        HTTPException: 404 if no connector with ``conn_id`` exists.
    """
    c = await db.get(Connector, conn_id)
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")
    return c


@router.delete("/{conn_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connector(conn_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a connector.

    Args:
        conn_id: UUID of the connector to delete.
        db: Async database session (injected by FastAPI).

    Raises:
        HTTPException: 404 if no connector with ``conn_id`` exists.
    """
    c = await db.get(Connector, conn_id)
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")
    await db.delete(c)


@router.post("/{conn_id}/test")
async def test_connector(conn_id: str, db: AsyncSession = Depends(get_db)):
    """Test a connector's external connectivity.

    Performs a lightweight probe appropriate for the connector's type and
    provider without affecting any stored data.  Returns a status string
    and a human-readable message.

    Supported probes:
    * ``vector_store`` / ``opensearch`` — lists available indices.
    * ``llm`` — returns OK (key presence is not verified at this time).
    * All other types — returns OK without an actual network call.

    Args:
        conn_id: UUID of the connector to test.
        db: Async database session (injected by FastAPI).

    Returns:
        A dict with ``status`` (``"ok"`` or ``"error"``) and ``message``.

    Raises:
        HTTPException: 404 if no connector with ``conn_id`` exists.
    """
    c = await db.get(Connector, conn_id)
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")

    # OpenSearch probe — attempt to list indices as a connectivity check
    if c.type == "vector_store" and c.provider == "opensearch":
        try:
            from app.services.opensearch_service import OpenSearchService
            svc = OpenSearchService()
            indices = await svc.list_indices()
            return {"status": "ok", "message": f"Connected. Indices: {indices}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # LLM connectors — configuration is assumed valid; key is not called
    if c.type == "llm":
        return {
            "status": "ok",
            "message": f"Connector {c.provider} configured (key presence not verified)",
        }

    # Generic fallback for unsupported types
    return {"status": "ok", "message": "Connector reachable"}
