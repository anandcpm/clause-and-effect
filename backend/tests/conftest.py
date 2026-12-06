"""Tests run fully offline: mock LLM + local hashing embeddings + a temp data dir."""
import os

import pytest

os.environ.update({"LLM_PROVIDER": "mock", "EMBEDDING_PROVIDER": "local",
                   "OPENAI_API_KEY": "", "AUTO_SEED": "false"})

from app.core.config import Settings  # noqa: E402
from app.deps import build_container, get_container  # noqa: E402
from app.seeding import seed  # noqa: E402


@pytest.fixture(scope="session")
def container(tmp_path_factory):
    settings = Settings(data_dir=tmp_path_factory.mktemp("data"))
    c = build_container(settings)
    c.llm.delay = 0
    assert seed(c) >= 40
    return c


@pytest.fixture(scope="session")
def client(container):
    from fastapi.testclient import TestClient

    from app.main import app

    app.dependency_overrides[get_container] = lambda: container
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
