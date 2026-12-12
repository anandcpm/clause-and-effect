"""Seed / reset the synthetic demo dataset. Used by scripts/seed.py and on first startup."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from app.deps import Container
from app.ingestion.extractors import extract_text

# Front-matter fields that decide who may read a document: a change to any of them re-indexes it.
META_KEYS = ("title", "department", "sensitivity", "client", "author", "lifecycle")

log = logging.getLogger(__name__)


def _unchanged(stored: dict | None, path: Path) -> bool:
    """Whether a stored seed document still matches its file (text and access metadata)."""
    if not stored:
        return False
    text, meta = extract_text(path.name, path.read_bytes())
    return stored.get("content") == text and all(
        str(stored.get(k) or "") == str(meta[k] or "") for k in META_KEYS if k in meta)


def seed(c: Container, reset: bool = False, only_changed: bool = False) -> int:
    """Index the seed documents. Idempotent: each file has a fixed id (`seed_<name>`), so a
    re-run replaces rather than duplicates. `only_changed` indexes just the files that are
    missing from the database or differ from it (used at startup, so a deployment picks up
    new or edited seed documents without a reset and without re-embedding the rest)."""
    docs_dir = c.settings.seed_dir / "documents"
    if not docs_dir.exists():
        log.warning("Seed directory %s not found", docs_dir)
        return 0
    if reset:
        c.store.reset()
        c.repo.reset_all()
    files = sorted(p for p in docs_dir.iterdir() if p.suffix.lower() in {".md", ".txt"})
    if only_changed:
        files = [p for p in files
                 if not _unchanged(c.repo.get_document(f"seed_{p.stem}"), p)]
        if not files:
            return 0
    ok = 0
    for path in files:
        doc = c.pipeline.ingest(path.name, path.read_bytes(), doc_id=f"seed_{path.stem}",
                                is_seed=True)
        ok += doc["status"] == "indexed"
        if doc["status"] != "indexed":
            log.error("Failed to index %s: %s", path.name, doc.get("error"))
    log.info("Seeded %d/%d documents", ok, len(files))
    return ok


def wipe_runtime_data(c: Container) -> None:
    """Delete everything under DATA_DIR except the directory itself."""
    c.store.reset()
    c.repo.reset_all()
    if c.settings.uploads_dir.exists():
        shutil.rmtree(c.settings.uploads_dir)
    c.settings.uploads_dir.mkdir(parents=True, exist_ok=True)


def reindex_all(c: Container) -> int:
    """Re-embed every stored document (e.g. after switching embedding provider/model,
    which uses a fresh vector collection)."""
    docs = c.repo.list_documents()
    for d in docs:
        c.pipeline.index(d["id"])
    return len(docs)
