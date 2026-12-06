"""Seed the synthetic demo dataset.

    uv run python -m scripts.seed           # add/refresh seed documents
    uv run python -m scripts.seed --reset   # wipe all documents, chats and metrics first
"""
import argparse

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.deps import get_container
from app.seeding import seed


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--reset", action="store_true", help="wipe documents, chats and metrics first")
    args = p.parse_args()
    configure_logging(get_settings().log_level)
    c = get_container()
    n = seed(c, reset=args.reset)
    print(f"Seeded {n} documents -> {c.store.count()} chunks "
          f"(embeddings: {c.embeddings.name}/{c.embeddings.model})")


if __name__ == "__main__":
    main()
