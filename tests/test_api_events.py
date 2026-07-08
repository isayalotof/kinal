"""
Tests for event API endpoints (external dependencies mocked)
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

VALID_EVENT = {
    "date_time": "2024-01-15T10:30:00",
    "type_log": "LINE_CROSS",
    "ip_cam": "192.168.1.100",
    "zone": "entrance",
    "in": 5,
    "out": 3,
    "direction": "in",
    "type_object": ["PERSON"],
}


def _setup_pipeline(mock_redis):
    """Configure the async pipeline context manager used by batch publish"""
    pipe = MagicMock()
    pipe.execute = AsyncMock(return_value=[])
    pipeline_cm = MagicMock()
    pipeline_cm.__aenter__ = AsyncMock(return_value=pipe)
    pipeline_cm.__aexit__ = AsyncMock(return_value=False)
    mock_redis.pipeline = MagicMock(return_value=pipeline_cm)
    return pipe


def test_create_event_success(client, mock_redis):
    response = client.post("/api/events/", json=VALID_EVENT)

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["event_count"] == 1
    mock_redis.xadd.assert_awaited_once()


def test_create_event_invalid_type(client):
    event = {**VALID_EVENT, "type_log": "NOT_A_TYPE"}
    response = client.post("/api/events/", json=event)
    assert response.status_code == 422


def test_create_event_missing_required(client):
    response = client.post("/api/events/", json={"type_log": "LINE_CROSS"})
    assert response.status_code == 422


def test_create_event_queue_down(client, mock_redis):
    mock_redis.xadd.side_effect = ConnectionError("redis down")
    response = client.post("/api/events/", json=VALID_EVENT)
    assert response.status_code == 503


def test_create_batch_success(client, mock_redis):
    pipe = _setup_pipeline(mock_redis)

    response = client.post(
        "/api/events/batch",
        json={"events": [VALID_EVENT, {**VALID_EVENT, "type_log": "ZONE_CHECK"}]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["event_count"] == 2
    assert pipe.xadd.call_count == 2


def test_create_batch_empty_rejected(client):
    response = client.post("/api/events/batch", json={"events": []})
    assert response.status_code == 422


def test_line_cross_endpoint(client, mock_redis):
    response = client.post("/api/events/line-cross", json=VALID_EVENT)
    assert response.status_code == 200
    mock_redis.xadd.assert_awaited_once()


def test_get_events(client, mock_clickhouse):
    rows = [{"type_log": "LINE_CROSS", "ip_cam": "192.168.1.100"}]
    result = MagicMock()
    result.named_results.return_value = iter(rows)
    mock_clickhouse.query.return_value = result

    response = client.get("/api/events/?limit=10&camera_ip=192.168.1.100")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert body["events"][0]["ip_cam"] == "192.168.1.100"

    # Filters must be passed as bound parameters, not interpolated into SQL
    _, kwargs = mock_clickhouse.query.call_args
    assert kwargs["parameters"]["camera_ip"] == "192.168.1.100"


def test_get_events_sql_injection_attempt(client, mock_clickhouse):
    """Malicious filter values must never be interpolated into the query text"""
    result = MagicMock()
    result.named_results.return_value = iter([])
    mock_clickhouse.query.return_value = result

    payload = "1' OR '1'='1"
    response = client.get("/api/events/", params={"camera_ip": payload})

    assert response.status_code == 200
    args, kwargs = mock_clickhouse.query.call_args
    assert payload not in args[0]
    assert kwargs["parameters"]["camera_ip"] == payload


def test_get_stats(client, mock_clickhouse):
    summary = MagicMock()
    summary.row_count = 1
    summary.first_row = (10, 2, "2024-01-01", "2024-01-31")
    by_type = MagicMock()
    by_type.result_rows = [("LINE_CROSS", 7), ("ZONE_CHECK", 3)]
    mock_clickhouse.query.side_effect = [summary, by_type]

    response = client.get("/api/events/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["total_events"] == 10
    assert body["events_by_type"] == {"LINE_CROSS": 7, "ZONE_CHECK": 3}


def test_queue_stats(client, mock_redis):
    mock_redis.xinfo_stream = AsyncMock(
        return_value={"length": 42, "last-generated-id": "5-0", "groups": 1}
    )
    mock_redis.xpending = AsyncMock(return_value={"pending": 3})

    response = client.get("/api/events/queue/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["stream_length"] == 42
    assert body["pending_messages"] == 3


@pytest.mark.parametrize("limit", [0, 1001])
def test_get_events_limit_bounds(client, limit):
    response = client.get(f"/api/events/?limit={limit}")
    assert response.status_code == 422
