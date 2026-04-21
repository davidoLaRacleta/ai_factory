"""
Prompt CRUD router.

Prompts are versioned Jinja2 templates stored in the database.  They can
be referenced by name from workflow nodes or rendered on demand via the
``/render`` endpoint.
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import Prompt
from app.schemas.schemas import PromptCreate, PromptUpdate, PromptOut

router = APIRouter(prefix="/prompts", tags=["Prompts"])


@router.get("/", response_model=list[PromptOut])
async def list_prompts(skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)):
    """List all stored prompt templates, ordered newest-first.

    Args:
        skip: Pagination offset.
        limit: Maximum number of records to return.
        db: Async database session (injected by FastAPI).

    Returns:
        A list of :class:`PromptOut` objects (may be empty).
    """
    stmt = select(Prompt).offset(skip).limit(limit).order_by(Prompt.updated_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=PromptOut, status_code=status.HTTP_201_CREATED)
async def create_prompt(payload: PromptCreate, db: AsyncSession = Depends(get_db)):
    """Create a new prompt template.

    New prompts start at version 1.  The ``variables`` field is a list of
    placeholder names expected in the Jinja2 template (informational only —
    not validated during creation).

    Args:
        payload: Prompt creation data (name, description, template, variables,
            tags).
        db: Async database session (injected by FastAPI).

    Returns:
        The newly created :class:`PromptOut` with server-assigned id and
        timestamps.
    """
    prompt = Prompt(
        id=str(uuid.uuid4()),
        name=payload.name,
        description=payload.description,
        template=payload.template,
        variables=payload.variables,
        tags=payload.tags,
    )
    db.add(prompt)
    await db.flush()
    await db.refresh(prompt)
    return prompt


@router.get("/{prompt_id}", response_model=PromptOut)
async def get_prompt(prompt_id: str, db: AsyncSession = Depends(get_db)):
    """Retrieve a single prompt template by its ID.

    Args:
        prompt_id: UUID of the prompt.
        db: Async database session (injected by FastAPI).

    Returns:
        The :class:`PromptOut` for the requested prompt.

    Raises:
        HTTPException: 404 if no prompt with ``prompt_id`` exists.
    """
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return p


@router.patch("/{prompt_id}", response_model=PromptOut)
async def update_prompt(prompt_id: str, payload: PromptUpdate, db: AsyncSession = Depends(get_db)):
    """Partially update a prompt template and increment its version counter.

    Only fields explicitly included in the request body are changed.  The
    version number is incremented on every successful update so callers can
    detect stale references.

    Args:
        prompt_id: UUID of the prompt to update.
        payload: Partial update data.  ``None`` values are excluded.
        db: Async database session (injected by FastAPI).

    Returns:
        The updated :class:`PromptOut`.

    Raises:
        HTTPException: 404 if no prompt with ``prompt_id`` exists.
    """
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")

    # Apply only the provided fields
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(p, k, v)

    # Bump version and refresh the timestamp
    p.version += 1
    p.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(p)
    return p


@router.delete("/{prompt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt(prompt_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a prompt template.

    Args:
        prompt_id: UUID of the prompt to delete.
        db: Async database session (injected by FastAPI).

    Raises:
        HTTPException: 404 if no prompt with ``prompt_id`` exists.
    """
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    await db.delete(p)


@router.post("/{prompt_id}/render")
async def render_prompt(prompt_id: str, variables: dict, db: AsyncSession = Depends(get_db)):
    """Preview a prompt by rendering its Jinja2 template with given variables.

    Useful for testing prompts before embedding them in a workflow.  The
    rendered string is returned without being persisted.

    Args:
        prompt_id: UUID of the prompt to render.
        variables: Key/value pairs to substitute into the Jinja2 template
            (e.g. ``{"query": "What is RAG?"}``).
        db: Async database session (injected by FastAPI).

    Returns:
        A dict with ``rendered`` (the final string), ``prompt_id``, and
        ``variables_used`` (list of variable names passed in).

    Raises:
        HTTPException: 404 if no prompt with ``prompt_id`` exists.
    """
    # Lazy import — Jinja2 is only needed for this endpoint
    from jinja2 import Template

    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")

    # Render the stored template with the caller-supplied variable values
    rendered = Template(p.template).render(**variables)
    return {
        "rendered": rendered,
        "prompt_id": prompt_id,
        "variables_used": list(variables.keys()),
    }
