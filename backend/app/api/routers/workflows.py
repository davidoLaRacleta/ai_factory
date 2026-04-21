"""
Workflow CRUD router.

Workflows belong to a use case and define a DAG of nodes that are executed
by the workflow engine.  Definitions can be provided either as a raw YAML
string or as a pre-parsed JSON dict.
"""

import uuid
from datetime import datetime

import yaml
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.models import Workflow, UseCase
from app.schemas.schemas import WorkflowCreate, WorkflowUpdate, WorkflowOut, WorkflowDefinition

router = APIRouter(prefix="/use-cases/{uc_id}/workflows", tags=["Workflows"])


def _parse_workflow_definition(payload: WorkflowCreate) -> dict:
    """Extract and validate a workflow definition from a creation payload.

    Accepts either a raw YAML string (``yaml_source``) or a pre-parsed
    JSON dict (``definition``).  In both cases the result is validated
    against the :class:`WorkflowDefinition` Pydantic schema before being
    returned.

    Args:
        payload: The workflow creation request body.

    Returns:
        A plain ``dict`` representing the validated workflow definition,
        ready to store in the ``Workflow.definition`` JSON column.

    Raises:
        HTTPException: 422 if the YAML or definition dict is structurally
            invalid, or if neither field is provided.
    """
    if payload.yaml_source:
        try:
            # Parse YAML text → Python dict, then validate with Pydantic
            parsed = yaml.safe_load(payload.yaml_source)
            WorkflowDefinition(**parsed)   # raises ValidationError on bad schema
            return parsed
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid workflow YAML: {e}")

    if payload.definition:
        try:
            # Validate the JSON definition dict against the Pydantic schema
            WorkflowDefinition(**payload.definition)
            return payload.definition
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid workflow definition: {e}")

    raise HTTPException(status_code=422, detail="Either yaml_source or definition must be provided")


@router.get("/", response_model=list[WorkflowOut])
async def list_workflows(uc_id: str, db: AsyncSession = Depends(get_db)):
    """List all workflows belonging to a use case.

    Args:
        uc_id: UUID of the parent use case.
        db: Async database session (injected by FastAPI).

    Returns:
        A list of :class:`WorkflowOut` objects ordered by most-recently
        updated first.

    Raises:
        HTTPException: 404 if the use case does not exist.
    """
    # Verify the parent use case exists before querying its workflows
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")

    stmt = (
        select(Workflow)
        .where(Workflow.use_case_id == uc_id)
        .order_by(Workflow.updated_at.desc())
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=WorkflowOut, status_code=status.HTTP_201_CREATED)
async def create_workflow(uc_id: str, payload: WorkflowCreate, db: AsyncSession = Depends(get_db)):
    """Create a new workflow under a use case.

    The workflow definition is parsed and validated before being stored.

    Args:
        uc_id: UUID of the parent use case.
        payload: Workflow creation data including name, description, and
            either ``yaml_source`` or ``definition``.
        db: Async database session (injected by FastAPI).

    Returns:
        The newly created :class:`WorkflowOut`.

    Raises:
        HTTPException: 404 if the use case does not exist.
        HTTPException: 422 if the workflow definition is invalid.
    """
    # Verify the parent use case exists
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")

    # Parse and validate the definition (raises 422 on failure)
    definition = _parse_workflow_definition(payload)

    wf = Workflow(
        id=str(uuid.uuid4()),
        use_case_id=uc_id,
        name=payload.name,
        description=payload.description,
        definition=definition,
        yaml_source=payload.yaml_source,
    )
    db.add(wf)
    await db.flush()
    await db.refresh(wf)
    return wf


@router.get("/{wf_id}", response_model=WorkflowOut)
async def get_workflow(uc_id: str, wf_id: str, db: AsyncSession = Depends(get_db)):
    """Retrieve a single workflow by its ID.

    Verifies that the workflow belongs to the specified use case to prevent
    cross-tenant data access.

    Args:
        uc_id: UUID of the parent use case.
        wf_id: UUID of the workflow.
        db: Async database session (injected by FastAPI).

    Returns:
        The :class:`WorkflowOut` for the requested workflow.

    Raises:
        HTTPException: 404 if the workflow does not exist or does not
            belong to the given use case.
    """
    wf = await db.get(Workflow, wf_id)
    # Also check use_case_id to prevent cross-tenant access
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return wf


@router.patch("/{wf_id}", response_model=WorkflowOut)
async def update_workflow(
    uc_id: str,
    wf_id: str,
    payload: WorkflowUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Partially update a workflow.

    If a new ``yaml_source`` is provided, it is parsed and replaces both
    the YAML source and the parsed definition.  If only ``definition`` is
    provided, it replaces the stored definition without touching the YAML.
    Simple fields (name, description, status) are updated independently.

    Args:
        uc_id: UUID of the parent use case.
        wf_id: UUID of the workflow to update.
        payload: Partial update data.
        db: Async database session (injected by FastAPI).

    Returns:
        The updated :class:`WorkflowOut`.

    Raises:
        HTTPException: 404 if the workflow does not exist or belongs to a
            different use case.
        HTTPException: 422 if a provided YAML or definition is invalid.
    """
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # YAML takes priority — parse it and update both the raw source and the dict
    if payload.yaml_source:
        try:
            parsed = yaml.safe_load(payload.yaml_source)
            WorkflowDefinition(**parsed)   # validate schema
            wf.definition = parsed
            wf.yaml_source = payload.yaml_source
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid YAML: {e}")
    elif payload.definition:
        # Replace definition dict directly (no YAML to update)
        wf.definition = payload.definition

    # Update simple scalar fields only when explicitly provided
    if payload.name:
        wf.name = payload.name
    if payload.description is not None:
        wf.description = payload.description
    if payload.status:
        wf.status = payload.status

    wf.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(wf)
    return wf


@router.delete("/{wf_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_workflow(uc_id: str, wf_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a workflow and its associated executions and node logs.

    Args:
        uc_id: UUID of the parent use case.
        wf_id: UUID of the workflow to delete.
        db: Async database session (injected by FastAPI).

    Raises:
        HTTPException: 404 if the workflow does not exist or belongs to a
            different use case.
    """
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    await db.delete(wf)


@router.get("/{wf_id}/yaml")
async def get_workflow_yaml(uc_id: str, wf_id: str, db: AsyncSession = Depends(get_db)):
    """Return the workflow definition as a YAML string.

    If the workflow was originally created with a ``yaml_source``, that
    original YAML is returned verbatim.  Otherwise the stored definition
    dict is serialised to YAML on the fly.

    Args:
        uc_id: UUID of the parent use case.
        wf_id: UUID of the workflow.
        db: Async database session (injected by FastAPI).

    Returns:
        A dict with a single ``"yaml"`` key containing the YAML string.

    Raises:
        HTTPException: 404 if the workflow does not exist or belongs to a
            different use case.
    """
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Prefer the original YAML source to preserve comments and formatting
    if wf.yaml_source:
        return {"yaml": wf.yaml_source}

    # Fall back to serialising the definition dict (no comments, sorted by
    # insertion order, unicode preserved)
    return {"yaml": yaml.dump(wf.definition, allow_unicode=True, sort_keys=False)}
