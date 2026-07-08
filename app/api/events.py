"""
API endpoints for camera events
"""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.clickhouse import clickhouse_client
from app.core.security import require_api_key
from app.models.events import (
    EventBatch,
    EventResponse,
    GenericCameraEvent,
    LineCrossEvent,
)
from app.services.event_service import event_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/events",
    tags=["events"],
    dependencies=[Depends(require_api_key)],
)


@router.post("/", response_model=EventResponse)
async def create_event(event: GenericCameraEvent):
    """
    Submit a single camera event

    Args:
        event: Camera event data

    Returns:
        EventResponse with processing status
    """
    response = await event_service.process_event(event)
    if not response.success:
        raise HTTPException(status_code=503, detail="Failed to queue event")
    return response


@router.post("/batch", response_model=EventResponse)
async def create_events_batch(batch: EventBatch):
    """
    Submit multiple camera events in a batch

    Args:
        batch: Batch of camera events

    Returns:
        EventResponse with processing status
    """
    response = await event_service.process_events_batch(batch.events)
    if not response.success:
        raise HTTPException(status_code=503, detail="Failed to queue event batch")
    return response


@router.post("/line-cross", response_model=EventResponse)
async def create_line_cross_event(event: LineCrossEvent):
    """
    Submit a LINE_CROSS event

    Args:
        event: Line crossing event data

    Returns:
        EventResponse with processing status
    """
    generic_event = GenericCameraEvent(**event.model_dump(by_alias=True))
    response = await event_service.process_event(generic_event)
    if not response.success:
        raise HTTPException(status_code=503, detail="Failed to queue event")
    return response


@router.get("/")
async def get_events(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    camera_ip: str | None = Query(default=None, max_length=255),
    event_type: str | None = Query(default=None, max_length=64),
    start_time: str | None = Query(default=None, max_length=64),
    end_time: str | None = Query(default=None, max_length=64),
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
        events = await asyncio.to_thread(
            clickhouse_client.get_events,
            limit=limit,
            offset=offset,
            camera_ip=camera_ip,
            event_type=event_type,
            start_time=start_time,
            end_time=end_time,
        )
        return {"events": events, "count": len(events), "limit": limit, "offset": offset}
    except Exception as e:
        logger.error(f"Error querying events: {e}")
        raise HTTPException(status_code=500, detail="Failed to query events") from e


@router.get("/stats")
async def get_event_statistics(
    start_time: str | None = Query(default=None, max_length=64),
    end_time: str | None = Query(default=None, max_length=64),
    camera_ip: str | None = Query(default=None, max_length=255),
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
        stats = await asyncio.to_thread(
            clickhouse_client.get_event_stats,
            start_time=start_time,
            end_time=end_time,
            camera_ip=camera_ip,
        )
        return stats
    except Exception as e:
        logger.error(f"Error getting event stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to get event statistics") from e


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
        raise HTTPException(status_code=500, detail="Failed to get queue statistics") from e
