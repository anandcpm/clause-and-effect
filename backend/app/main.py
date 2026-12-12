"""FastAPI entry point:  uvicorn app.main:app --reload"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.api.routes import auth, chat, documents, evals, playground, search, system
from app.core import access
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.deps import get_container

log = logging.getLogger("clause_effect")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    c = get_container()
    log.info("Clause & Effect starting: llm=%s/%s embeddings=%s/%s data_dir=%s",
             c.llm.name, c.llm.model, c.embeddings.name, c.embeddings.model, settings.data_dir)
    if c.llm.name == "mock":
        log.warning("OFFLINE DEMO MODE: no OPENAI_API_KEY — answers are extractive, not generated")
    from app.seeding import reindex_all, seed

    if settings.auto_seed and not c.repo.list_documents():
        log.info("Empty database — seeding synthetic demo dataset")
        seed(c)
    elif c.repo.list_documents() and (c.store.count() == 0 or c.repo.count_chunks() == 0):
        log.info("Vector collection or keyword index is empty — re-indexing stored documents")
        reindex_all(c)
    if settings.auto_seed and (added := seed(c, only_changed=True)):
        log.info("Added or refreshed %d seed documents", added)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Clause & Effect API", version="0.1.0", lifespan=lifespan,
                  description="Enterprise RAG demo for BetterCallAI (fictional, synthetic data)")
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type", "X-Persona"],
    )

    @app.middleware("http")
    async def access_gate(request: Request, call_next):
        """Shared-password gate and LLM rate limits (both off unless configured)."""
        if request.url.path.startswith("/api/"):
            s = request.app.dependency_overrides.get(get_settings, get_settings)()
            if (blocked := access.gate(s, request)) is not None:
                return blocked
        return await call_next(request)

    @app.get("/api/healthz", include_in_schema=False)
    def healthz():  # liveness probe for the host; reveals nothing
        return {"status": "ok"}

    for r in (auth.router, system.router, documents.router, chat.router, search.router,
              playground.router, evals.router):
        app.include_router(r, prefix="/api")
    _serve_frontend(app, settings)
    return app


def _serve_frontend(app: FastAPI, settings: Settings) -> None:
    """In the single-container deployment FastAPI also serves the built React app, so the UI
    and the API share one origin (no CORS, and the access cookie just works)."""
    dist = settings.frontend_dist
    if not (dist / "index.html").is_file():
        return  # local dev: Vite serves the UI and proxies /api
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        f = (root / path).resolve()
        if path and f.is_file() and f.is_relative_to(root):
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") \
                else "no-cache"
            return FileResponse(f, headers={"Cache-Control": cache})
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})


app = create_app()
