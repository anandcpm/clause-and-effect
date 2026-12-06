"""Composition root: builds the singletons once and hands them to the API layer.

This is the only place that decides *which* implementation backs each interface.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from fastapi import Header, Request

from app.core.config import Settings, get_settings
from app.db.database import Database
from app.db.repository import Repository
from app.ingestion.pipeline import IngestionPipeline
from app.permissions.personas import Persona, get_persona
from app.providers.embeddings.base import EmbeddingProvider
from app.providers.embeddings.factory import build_embeddings
from app.providers.llm.base import LLMProvider
from app.providers.llm.factory import build_llm
from app.providers.vectorstore.chroma_store import ChromaVectorStore
from app.rag.retriever import Retriever
from app.rag.service import ChatService
from app.evals.runner import EvalRunner
from app.playground.service import PlaygroundService
from app.search.service import SearchService


@dataclass
class Container:
    settings: Settings
    repo: Repository
    embeddings: EmbeddingProvider
    store: ChromaVectorStore
    llm: LLMProvider
    pipeline: IngestionPipeline
    retriever: Retriever
    chat: ChatService
    search: SearchService
    playground: PlaygroundService
    evals: EvalRunner


def build_container(settings: Settings) -> Container:
    settings.ensure_dirs()
    repo = Repository(Database(settings.sqlite_path))
    embeddings = build_embeddings(settings)
    store = ChromaVectorStore(settings.chroma_dir, f"clause_effect_{embeddings.collection_suffix}")
    llm = build_llm(settings)
    if settings.daily_budget_usd > 0 and llm.name != "mock":
        from app.providers.llm.budget import BudgetedLLM
        from app.providers.llm.mock_provider import MockProvider

        llm = BudgetedLLM(llm, MockProvider(), settings.daily_budget_usd, repo.cost_today)
    retriever = Retriever(embeddings, store)
    search = SearchService(repo, embeddings, store, settings.similarity_threshold)
    playground = PlaygroundService(settings, repo, retriever, search, llm)
    return Container(
        settings=settings, repo=repo, embeddings=embeddings, store=store, llm=llm,
        pipeline=IngestionPipeline(repo, embeddings, store, settings.chunk_size,
                                   settings.chunk_overlap),
        retriever=retriever, chat=ChatService(settings, repo, retriever, llm),
        search=search, playground=playground, evals=EvalRunner(settings, repo, playground),
    )


@lru_cache
def get_container() -> Container:
    return build_container(get_settings())


def current_persona(x_persona: str | None = Header(default=None)) -> Persona:
    """SIMULATED identity: the persona id comes from a request header the UI sets.
    In production this would be derived from a verified SSO session / JWT."""
    return get_persona(x_persona)


def current_visitor(request: Request) -> str:
    """Random id from the access cookie when the shared-password gate is on (see
    core/access.py), else "". Keeps each visitor's conversations private to them."""
    return getattr(request.state, "visitor", "")
