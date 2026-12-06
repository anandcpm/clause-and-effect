"""Seed / reset the synthetic demo dataset. Used by scripts/seed.py and on first startup."""
from __future__ import annotations

import logging
import shutil

from app.deps import Container

log = logging.getLogger(__name__)


def seed(c: Container, reset: bool = False) -> int:
    docs_dir = c.settings.seed_dir / "documents"
    if not docs_dir.exists():
        log.warning("Seed directory %s not found", docs_dir)
        return 0
    if reset:
        c.store.reset()
        c.repo.reset_all()
    files = sorted(p for p in docs_dir.iterdir() if p.suffix.lower() in {".md", ".txt"})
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
