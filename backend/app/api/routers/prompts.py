from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
import uuid

from app.core.database import get_db
from app.models.models import Prompt
from app.schemas.schemas import PromptCreate, PromptUpdate, PromptOut

router = APIRouter(prefix="/prompts", tags=["Prompts"])


@router.get("/", response_model=list[PromptOut])
async def list_prompts(skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)):
    stmt = select(Prompt).offset(skip).limit(limit).order_by(Prompt.updated_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/", response_model=PromptOut, status_code=status.HTTP_201_CREATED)
async def create_prompt(payload: PromptCreate, db: AsyncSession = Depends(get_db)):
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
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    return p


@router.patch("/{prompt_id}", response_model=PromptOut)
async def update_prompt(prompt_id: str, payload: PromptUpdate, db: AsyncSession = Depends(get_db)):
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(p, k, v)
    p.version += 1
    p.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(p)
    return p


@router.delete("/{prompt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_prompt(prompt_id: str, db: AsyncSession = Depends(get_db)):
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    await db.delete(p)


@router.post("/{prompt_id}/render")
async def render_prompt(prompt_id: str, variables: dict, db: AsyncSession = Depends(get_db)):
    """Preview a prompt with given variable values."""
    from jinja2 import Template
    p = await db.get(Prompt, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="Prompt not found")
    rendered = Template(p.template).render(**variables)
    return {"rendered": rendered, "prompt_id": prompt_id, "variables_used": list(variables.keys())}
