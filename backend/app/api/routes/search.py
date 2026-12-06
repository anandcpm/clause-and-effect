from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.deps import Container, current_persona, get_container
from app.permissions.personas import Persona
from app.search.service import SearchFilters

router = APIRouter(tags=["search"])


@router.get("/search")
def search(
    q: str = Query(min_length=1, max_length=500),
    mode: Literal["keyword", "semantic", "hybrid"] = "hybrid",
    department: str | None = None,
    doc_type: str | None = None,
    source: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    persona: Persona = Depends(current_persona),
    c: Container = Depends(get_container),
):
    """Search company knowledge directly (no LLM). Results are filtered by the persona's
    simulated permissions before they leave the server."""
    return c.search.search(q.strip(), persona, mode,
                           SearchFilters(department or None, doc_type or None, source or None),
                           limit)
