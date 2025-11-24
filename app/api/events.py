"""
API endpoints for camera events
"""
from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
import logging

from app.models.events import (
    GenericCameraEvent,
    EventBatch,
    EventResponse,
    LineCrossEvent,
    ZoneCheckEvent,
    ClusterCheckEvent,
    ObjectsCounterEvent
)
from app.services.event_service import event_service
from app.core.clickhouse import clickhouse_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/events", tags=["events"])


@router.post("/", response_model=EventResponse)
async def create_event(event: GenericCameraEvent):
    """
    Submit a single camera event

    Args:
        event: Camera event data

    Returns:
        EventResponse with processing status
    """
    try:
        response = await event_service.process_event(event)
        return response
    except Exception as e:
        logger.error(f"Error creating event: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", response_model=EventResponse)
async def create_events_batch(batch: EventBatch):
    """
    Submit multiple camera events in a batch

    Args:
        batch: Batch of camera events

    Returns:
        EventResponse with processing status
    """
    try:
        response = await event_service.process_events_batch(batch.events)
        return response
    except Exception as e:
        logger.error(f"Error creating batch: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/line-cross", response_model=EventResponse)
async def create_line_cross_event(event: LineCrossEvent):
    """
    Submit a LINE_CROSS event

    Args:
        event: Line crossing event data

    Returns:
        EventResponse with processing status
    """
    try:
        # Convert to generic event
        generic_event = GenericCameraEvent(**event.model_dump(by_alias=True))
        response = await event_service.process_event(generic_event)
        return response
    except Exception as e:
        logger.error(f"Error creating line cross event: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/")
async def get_events(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    camera_ip: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
    start_time: Optional[str] = Query(default=None),
    end_time: Optional[str] = Query(default=None)
):
    """
    Query camera events with filters

    Args:
        limit: Maximum number of events to return
        offset: Number of events to skip
        camera_ip: Filter by camera IP
        event_type: Filter by event type
        start_time: Start timestamp (ISO format)
        end_time: End timestamp (ISO format)

    Returns:
        List of events
    """
    try:
        events = clickhouse_client.get_events(
            limit=limit,
            offset=offset,
            camera_ip=camera_ip,
            event_type=event_type,
            start_time=start_time,
            end_time=end_time
        )
        return {
            "events": events,
            "count": len(events),
            "limit": limit,
            "offset": offset
        }
    except Exception as e:
        logger.error(f"Error querying events: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_event_statistics(
    start_time: Optional[str] = Query(default=None),
    end_time: Optional[str] = Query(default=None),
    camera_ip: Optional[str] = Query(default=None)
):
    """
    Get event statistics

    Args:
        start_time: Start timestamp (ISO format)
        end_time: End timestamp (ISO format)
        camera_ip: Filter by camera IP

    Returns:
        Event statistics
    """
    try:
        stats = clickhouse_client.get_event_stats(
            start_time=start_time,
            end_time=end_time,
            camera_ip=camera_ip
        )
        return stats
    except Exception as e:
        logger.error(f"Error getting event stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/queue/stats")
async def get_queue_statistics():
    """
    Get queue statistics

    Returns:
        Queue statistics
    """
    try:
        stats = await event_service.get_queue_stats()
        return stats
    except Exception as e:
        logger.error(f"Error getting queue stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
