from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
import uuid
import yaml

from app.core.database import get_db
from app.models.models import Workflow, UseCase
from app.schemas.schemas import WorkflowCreate, WorkflowUpdate, WorkflowOut, WorkflowDefinition

router = APIRouter(prefix="/use-cases/{uc_id}/workflows", tags=["Workflows"])


def _parse_workflow_definition(payload: WorkflowCreate) -> dict:
    """Parse YAML source into definition dict, or use provided JSON definition."""
    if payload.yaml_source:
        try:
            parsed = yaml.safe_load(payload.yaml_source)
            # Validate via pydantic
            WorkflowDefinition(**parsed)
            return parsed
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid workflow YAML: {e}")
    if payload.definition:
        try:
            WorkflowDefinition(**payload.definition)
            return payload.definition
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid workflow definition: {e}")
    raise HTTPException(status_code=422, detail="Either yaml_source or definition must be provided")


@router.get("/", response_model=list[WorkflowOut])
async def list_workflows(uc_id: str, db: AsyncSession = Depends(get_db)):
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")
    stmt = select(Workflow).where(Workflow.use_case_id == uc_id).order_by(Workflow.updated_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=WorkflowOut, status_code=status.HTTP_201_CREATED)
async def create_workflow(uc_id: str, payload: WorkflowCreate, db: AsyncSession = Depends(get_db)):
    uc = await db.get(UseCase, uc_id)
    if not uc:
        raise HTTPException(status_code=404, detail="Use case not found")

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
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return wf


@router.patch("/{wf_id}", response_model=WorkflowOut)
async def update_workflow(uc_id: str, wf_id: str, payload: WorkflowUpdate, db: AsyncSession = Depends(get_db)):
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")

    if payload.yaml_source:
        try:
            parsed = yaml.safe_load(payload.yaml_source)
            WorkflowDefinition(**parsed)
            wf.definition = parsed
            wf.yaml_source = payload.yaml_source
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Invalid YAML: {e}")
    elif payload.definition:
        wf.definition = payload.definition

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
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    await db.delete(wf)


@router.get("/{wf_id}/yaml")
async def get_workflow_yaml(uc_id: str, wf_id: str, db: AsyncSession = Depends(get_db)):
    """Return the workflow as YAML (for display / export)."""
    wf = await db.get(Workflow, wf_id)
    if not wf or wf.use_case_id != uc_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    if wf.yaml_source:
        return {"yaml": wf.yaml_source}
    # Generate YAML from stored definition
    return {"yaml": yaml.dump(wf.definition, allow_unicode=True, sort_keys=False)}
