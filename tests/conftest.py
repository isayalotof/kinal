"""
Shared test fixtures
"""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core import clickhouse as clickhouse_module
from app.core import redis as redis_module
from app.main import app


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
