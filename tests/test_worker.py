"""
Tests for worker event conversion
"""

from datetime import datetime

import pytest

from app.workers.event_worker import event_to_row


def test_event_to_row_full():
    event = {
        "date_time": "2024-01-15T10:30:00",
        "type_log": "LINE_CROSS",
        "ip_cam": "192.168.1.100",
        "zone": "entrance",
        "in": 5,
        "out": 3,
        "direction": "in",
        "type_object": ["PERSON"],
    }

    row = event_to_row(event)

    assert row["date_time"] == datetime(2024, 1, 15, 10, 30, 0)
    assert row["type_log"] == "LINE_CROSS"
    assert row["in_count"] == 5
    assert row["out_count"] == 3
    assert row["type_object"] == ["PERSON"]
    assert row["objects"] == "{}"


def test_event_to_row_unix_timestamp():
    event = {
        "date_time": 1705318200,
        "type_log": "ZONE_CHECK",
        "ip_cam": "192.168.1.101",
        "from": 1,
        "to": 2,
    }

    row = event_to_row(event)

    assert isinstance(row["date_time"], datetime)
    assert row["from_zone"] == 1
    assert row["to_zone"] == 2
    assert row["in_count"] == 0


def test_event_to_row_space_separated_datetime():
    """json.dumps(default=str) serializes datetimes with a space separator"""
    event = {
        "date_time": "2024-01-15 10:30:00",
        "type_log": "LINE_CROSS",
        "ip_cam": "192.168.1.100",
    }

    row = event_to_row(event)
    assert row["date_time"] == datetime(2024, 1, 15, 10, 30, 0)


def test_event_to_row_missing_required():
    with pytest.raises(ValueError):
        event_to_row({"type_log": "LINE_CROSS", "ip_cam": "1.2.3.4"})

    with pytest.raises(ValueError):
        event_to_row({"date_time": "2024-01-15T10:30:00", "ip_cam": "1.2.3.4"})


def test_event_to_row_bad_datetime():
    with pytest.raises(ValueError):
        event_to_row(
            {
                "date_time": "not-a-date",
                "type_log": "LINE_CROSS",
                "ip_cam": "1.2.3.4",
            }
        )
