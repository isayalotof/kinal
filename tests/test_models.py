"""
Tests for Pydantic models
"""
import pytest
from datetime import datetime
from app.models.events import (
    GenericCameraEvent,
    LineCrossEvent,
    EventType,
    Direction
)


def test_generic_camera_event_valid():
    """Test valid generic camera event"""
    event = GenericCameraEvent(
        date_time="2024-01-15T10:30:00",
        type_log=EventType.LINE_CROSS,
        ip_cam="192.168.1.100",
        zone="entrance",
        **{"in": 5, "out": 3}
    )

    assert event.type_log == EventType.LINE_CROSS
    assert event.ip_cam == "192.168.1.100"
    assert event.zone == "entrance"
    assert event.in_count == 5
    assert event.out_count == 3


def test_line_cross_event():
    """Test LINE_CROSS event"""
    event = LineCrossEvent(
        date_time=datetime(2024, 1, 15, 10, 30, 0),
        ip_cam="192.168.1.100",
        zone="entrance",
        **{"in": 5, "out": 3},
        direction=Direction.IN,
        type_object=["PERSON", "CAR"]
    )

    assert event.type_log == EventType.LINE_CROSS
    assert event.in_count == 5
    assert event.out_count == 3
    assert event.direction == Direction.IN
    assert "PERSON" in event.type_object


def test_datetime_parsing():
    """Test datetime parsing from various formats"""
    # ISO string
    event1 = GenericCameraEvent(
        date_time="2024-01-15T10:30:00",
        type_log=EventType.LINE_CROSS,
        ip_cam="192.168.1.100"
    )
    assert isinstance(event1.date_time, datetime)

    # Unix timestamp
    event2 = GenericCameraEvent(
        date_time=1705318200,
        type_log=EventType.LINE_CROSS,
        ip_cam="192.168.1.100"
    )
    assert isinstance(event2.date_time, datetime)

    # Datetime object
    event3 = GenericCameraEvent(
        date_time=datetime(2024, 1, 15, 10, 30, 0),
        type_log=EventType.LINE_CROSS,
        ip_cam="192.168.1.100"
    )
    assert isinstance(event3.date_time, datetime)


def test_event_to_clickhouse_dict():
    """Test conversion to ClickHouse format"""
    event = GenericCameraEvent(
        date_time="2024-01-15T10:30:00",
        type_log=EventType.LINE_CROSS,
        ip_cam="192.168.1.100",
        zone="entrance",
        **{"in": 5, "out": 3},
        direction="in",
        type_object=["PERSON"]
    )

    ch_dict = event.to_clickhouse_dict()

    assert ch_dict["type_log"] == "LINE_CROSS"
    assert ch_dict["ip_cam"] == "192.168.1.100"
    assert ch_dict["zone"] == "entrance"
    assert ch_dict["in_count"] == 5
    assert ch_dict["out_count"] == 3
    assert ch_dict["type_object"] == ["PERSON"]


def test_invalid_event_type():
    """Test invalid event type"""
    with pytest.raises(ValueError):
        GenericCameraEvent(
            date_time="2024-01-15T10:30:00",
            type_log="INVALID_TYPE",
            ip_cam="192.168.1.100"
        )
