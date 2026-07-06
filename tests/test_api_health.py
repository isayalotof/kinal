"""
Tests for health endpoints
"""

from unittest.mock import AsyncMock


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_live(client):
    response = client.get("/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


def test_ready_ok(client, mock_clickhouse, mock_redis):
    mock_clickhouse.query.return_value.first_row = [1]

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_ready_clickhouse_down(client, mock_clickhouse, mock_redis):
    mock_clickhouse.query.side_effect = ConnectionError("clickhouse down")

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not ready"


def test_ready_redis_down(client, mock_clickhouse, mock_redis):
    mock_clickhouse.query.return_value.first_row = [1]
    mock_redis.ping.side_effect = ConnectionError("redis down")

    response = client.get("/ready")

    assert response.status_code == 503


def test_detailed_health_degraded(client, mock_clickhouse, mock_redis):
    mock_clickhouse.query.side_effect = ConnectionError("clickhouse down")
    mock_redis.xinfo_stream = AsyncMock(return_value={"length": 0})
    mock_redis.xpending = AsyncMock(return_value={"pending": 0})

    response = client.get("/health/detailed")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unhealthy"
    assert body["dependencies"]["clickhouse"]["status"] == "unhealthy"
    assert body["dependencies"]["redis"]["status"] == "healthy"


def test_metrics_endpoint(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
