"""
Tests for API key authentication
"""

import pytest

from app.core.config import settings

VALID_EVENT = {
    "date_time": "2024-01-15T10:30:00",
    "type_log": "LINE_CROSS",
    "ip_cam": "192.168.1.100",
}


@pytest.fixture
def api_key_enabled(monkeypatch):
    monkeypatch.setattr(settings, "api_key", "test-secret-key")


def test_no_key_configured_allows_access(client):
    response = client.post("/api/events/", json=VALID_EVENT)
    assert response.status_code == 200


def test_missing_key_rejected(client, api_key_enabled):
    response = client.post("/api/events/", json=VALID_EVENT)
    assert response.status_code == 401


def test_wrong_key_rejected(client, api_key_enabled):
    response = client.post("/api/events/", json=VALID_EVENT, headers={"X-API-Key": "wrong"})
    assert response.status_code == 401


def test_correct_key_accepted(client, api_key_enabled):
    response = client.post(
        "/api/events/", json=VALID_EVENT, headers={"X-API-Key": "test-secret-key"}
    )
    assert response.status_code == 200


def test_health_not_protected(client, api_key_enabled):
    response = client.get("/health")
    assert response.status_code == 200
