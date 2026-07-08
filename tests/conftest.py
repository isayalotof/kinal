"""
Shared test fixtures
"""

import os

# Isolate tests from any local .env: real env vars take precedence over
# the dotenv file, so pin the settings the test suite depends on before
# the application (and its global Settings instance) is imported.
os.environ.update(
    {
        "APP_ENV": "development",
        "DEBUG": "false",
        "LOG_LEVEL": "INFO",
        "LOG_FORMAT": "text",
        "API_KEY": "",
        "CORS_ORIGINS": "",
    }
)

from unittest.mock import AsyncMock, MagicMock  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core import clickhouse as clickhouse_module  # noqa: E402
from app.core import redis as redis_module  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def mock_redis(monkeypatch):
    """Replace the Redis connection with an async mock"""
    mock = AsyncMock()
    mock.xadd = AsyncMock(return_value="1-0")
    mock.ping = AsyncMock(return_value=True)
    monkeypatch.setattr(redis_module.redis_client, "_redis", mock)
    return mock


@pytest.fixture
def mock_clickhouse(monkeypatch):
    """Replace the ClickHouse connection with a mock"""
    mock = MagicMock()
    monkeypatch.setattr(clickhouse_module.clickhouse_client, "_client", mock)
    return mock


@pytest.fixture
def client(mock_redis, mock_clickhouse):
    """Test client with mocked external dependencies.

    Instantiated without a context manager so FastAPI lifespan
    (real connection setup) does not run.
    """
    return TestClient(app, raise_server_exceptions=False)
