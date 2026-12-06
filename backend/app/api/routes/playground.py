from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.deps import Container, current_persona, get_container
from app.permissions.personas import Persona
from app.permissions.policy import can_access
from app.playground.service import RunConfig

router = APIRouter(tags=["playground"])


class RunConfigIn(BaseModel):
    mode: Literal["rag", "llm_only"] = "rag"
    retrieval: Literal["semantic", "keyword", "hybrid"] = "semantic"
    top_k: int = Field(default=5, ge=1, le=20)
    threshold: float | None = Field(default=None, ge=0, le=1)
    temperature: float | None = Field(default=None, ge=0, le=2)
    model: str | None = Field(default=None, max_length=80)
    system_prompt: str | None = Field(default=None, max_length=8000)
    ranking: Literal["relevance", "enterprise"] = "relevance"
    guardrails: bool = False
    cache: bool = False

    def to_config(self) -> RunConfig:
        return RunConfig(**self.model_dump(include=set(RunConfigIn.model_fields)))


class RunRequest(RunConfigIn):
    question: str = Field(min_length=1, max_length=2000)


class ChunkPreviewRequest(BaseModel):
    document_id: str
    chunk_size: int = Field(ge=200, le=4000)
    chunk_overlap: int = Field(ge=0, le=1000)

    @model_validator(mode="after")
    def _overlap_smaller(self):
        if self.chunk_overlap >= self.chunk_size // 2:
            raise ValueError("chunk_overlap must be less than half of chunk_size")
        return self


@router.get("/playground/config")
def config(c: Container = Depends(get_container)):
    return c.playground.defaults()


@router.post("/playground/run")
def run(req: RunRequest, persona: Persona = Depends(current_persona),
        c: Container = Depends(get_container)):
    if req.model and req.model not in c.playground.models():
        raise HTTPException(400, f"Model must be one of {c.playground.models()}")
    return c.playground.run(req.question.strip(), persona, req.to_config())


@router.post("/playground/chunks")
def chunk_preview(req: ChunkPreviewRequest, persona: Persona = Depends(current_persona),
                  c: Container = Depends(get_container)):
    doc = c.repo.get_document(req.document_id)
    if not doc or not can_access(persona, doc):  # same 404 either way: don't reveal existence
        raise HTTPException(404, "Document not found")
    return c.playground.chunk_preview(doc, req.chunk_size, req.chunk_overlap)
