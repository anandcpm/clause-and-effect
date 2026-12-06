from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.routes.playground import RunConfigIn
from app.deps import Container, get_container

router = APIRouter(tags=["evals"])


class EvalRunRequest(RunConfigIn):
    label: str | None = Field(default=None, max_length=80)
    question_ids: list[str] | None = None


@router.get("/evals/questions")
def questions(c: Container = Depends(get_container)):
    return c.evals.questions()


@router.post("/evals/runs", status_code=201)
def run(req: EvalRunRequest, c: Container = Depends(get_container)):
    """Runs synchronously: ~10 questions. Each question uses its own persona, not the caller's."""
    if req.model and req.model not in c.playground.models():
        raise HTTPException(400, f"Model must be one of {c.playground.models()}")
    return c.evals.run(req.to_config(), req.label, req.question_ids)


@router.get("/evals/runs")
def runs(c: Container = Depends(get_container)):
    return c.repo.list_eval_runs()


@router.get("/evals/runs/{run_id}")
def run_detail(run_id: str, c: Container = Depends(get_container)):
    run = c.repo.get_eval_run(run_id)
    if not run:
        raise HTTPException(404, "Eval run not found")
    return run
