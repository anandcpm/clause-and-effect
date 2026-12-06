"""FastAPI entry point:  uvicorn app.main:app --reload"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import chat, documents, evals, playground, search, system
from app.core.config import get_settings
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
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Clause & Effect API", version="0.1.0", lifespan=lifespan,
                  description="Enterprise RAG demo for BetterCallAI (fictional, synthetic data)")
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type", "X-Persona"],
    )
    for r in (system.router, documents.router, chat.router, search.router, playground.router,
              evals.router):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
