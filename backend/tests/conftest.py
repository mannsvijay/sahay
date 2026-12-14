"""Test configuration: everything runs in MOCK_LLM mode with no network access."""
import os
import sys
from pathlib import Path

os.environ["MOCK_LLM"] = "true"
os.environ["GROQ_API_KEY"] = ""
os.environ["LLM_CACHE"] = "false"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["EMBEDDING_BACKEND"] = "hash"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session")
def store():
    from app.services.data_store import get_store
    return get_store()


@pytest.fixture(scope="session")
def runner():
    from app.services.agent_runner import get_runner
    return get_runner()


@pytest.fixture(scope="session")
def client(runner):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c
