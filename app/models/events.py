"""
Pydantic models for camera surveillance events
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventType(str, Enum):
    """Types of surveillance events"""

    LINE_CROSS = "LINE_CROSS"
    CLUSTER_CHECK = "CLUSTER_CHECK"
    OBJECTS_COUNTER = "OBJECTS_COUNTER"
    ZONE_CHECK = "ZONE_CHECK"


class ObjectType(str, Enum):
    """Types of detected objects"""

    PERSON = "PERSON"
    CAR = "CAR"
    TRUCK = "TRUCK"
    BICYCLE = "BICYCLE"
    MOTORCYCLE = "MOTORCYCLE"


class Direction(str, Enum):
    """Direction of movement"""

    IN = "in"
    OUT = "out"
    UNKNOWN = "unknown"


class CameraEventBase(BaseModel):
    """Base model for all camera events"""

    model_config = ConfigDict(populate_by_name=True)

    date_time: datetime | int | str = Field(
        ..., description="Event timestamp (datetime, unix timestamp, or ISO string)"
    )
    type_log: EventType = Field(..., description="Type of surveillance event")
    ip_cam: str = Field(..., description="Camera IP address")

    @field_validator("date_time", mode="before")
    @classmethod
    def parse_datetime(cls, v: datetime | int | str) -> datetime:
        """Parse datetime from various formats"""
        if isinstance(v, datetime):
            return v
        elif isinstance(v, int):
            # Assume unix timestamp
            return datetime.fromtimestamp(v)
        elif isinstance(v, str):
            # Try to parse ISO format
            try:
                return datetime.fromisoformat(v.replace("Z", "+00:00"))
            except ValueError:
                # Try other common formats
                from dateutil import parser

                return parser.parse(v)
        else:
            raise ValueError(f"Cannot parse datetime from {type(v)}")

    @field_validator("ip_cam")
    @classmethod
    def validate_ip(cls, v: str) -> str:
        """Validate IP address format"""
        import ipaddress

        try:
            ipaddress.ip_address(v)
            return v
        except ValueError:
            # If not a valid IP, might be hostname, allow it
            return v


class LineCrossEvent(CameraEventBase):
    """Event for line crossing detection"""

    type_log: EventType = Field(default=EventType.LINE_CROSS)
    zone: str | None = Field(None, description="Zone name")
    in_count: int = Field(default=0, ge=0, alias="in")
    out_count: int = Field(default=0, ge=0, alias="out")
    direction: Direction | None = Field(None, description="Direction of crossing")
    type_object: list[str] = Field(default_factory=list, description="Types of detected objects")


class ZoneCheckEvent(CameraEventBase):
    """Event for zone check/occupancy"""

    type_log: EventType = Field(default=EventType.ZONE_CHECK)
    from_zone: int | None = Field(None, alias="from", description="Source zone ID")
    to_zone: int | None = Field(None, alias="to", description="Destination zone ID")
    objects: str | None = Field(None, description="Detected objects as JSON string")


class ClusterCheckEvent(CameraEventBase):
    """Event for cluster/crowd detection"""

    type_log: EventType = Field(default=EventType.CLUSTER_CHECK)
    zone: str | None = Field(None, description="Zone name")
    objects: str | None = Field(None, description="Detected objects as JSON string")


class ObjectsCounterEvent(CameraEventBase):
    """Event for counting objects"""

    type_log: EventType = Field(default=EventType.OBJECTS_COUNTER)
    zone: str | None = Field(None, description="Zone name")
    type_object: list[str] = Field(default_factory=list, description="Types of detected objects")
    objects: str | None = Field(None, description="Detected objects as JSON string")


class GenericCameraEvent(CameraEventBase):
    """Generic event model that accepts all fields"""

    zone: str | None = None
    in_count: int | None = Field(None, ge=0, alias="in")
    out_count: int | None = Field(None, ge=0, alias="out")
    direction: str | None = None
    type_object: list[str] | None = None
    from_zone: int | None = Field(None, alias="from")
    to_zone: int | None = Field(None, alias="to")
    objects: str | None = None

    def to_clickhouse_dict(self) -> dict:
        """Convert to ClickHouse-compatible dictionary"""
        data = {
            "date_time": self.date_time,
            "type_log": self.type_log.value,
            "ip_cam": self.ip_cam,
            "zone": self.zone,
            "in_count": self.in_count or 0,
            "out_count": self.out_count or 0,
            "direction": self.direction,
            "type_object": self.type_object or [],
            "from_zone": self.from_zone,
            "to_zone": self.to_zone,
            "objects": self.objects or "{}",
        }
        return data


class EventBatch(BaseModel):
    """Batch of events for bulk processing"""

    events: list[GenericCameraEvent] = Field(..., min_length=1, max_length=10000)

    @field_validator("events")
    @classmethod
    def validate_batch_size(cls, v: list[GenericCameraEvent]) -> list[GenericCameraEvent]:
        """Validate batch size constraints"""
        if len(v) > 10000:
            raise ValueError("Batch size exceeds maximum of 10000 events")
        return v


class EventResponse(BaseModel):
    """Response model for event submission"""

    success: bool
    message: str
    event_count: int = 0
    processing_time_ms: float | None = None


class EventStats(BaseModel):
    """Statistics for event processing"""

    total_events: int
    events_by_type: dict[str, int]
    events_by_camera: dict[str, int]
    time_range: dict[str, datetime]
    processing_rate: float  # events per second
