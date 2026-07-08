"""
Event processing service
"""

import logging
import time
from typing import Any

from app.core.metrics import EVENTS_PUBLISHED_TOTAL
from app.core.redis import redis_client
from app.models.events import EventResponse, GenericCameraEvent

logger = logging.getLogger(__name__)


class EventService:
    """Service for handling camera events"""

    async def process_event(self, event: GenericCameraEvent) -> EventResponse:
        """
        Process a single camera event

        Args:
            event: Camera event to process

        Returns:
            EventResponse with processing status
        """
        start_time = time.time()

        try:
            # Publish event to Redis Stream
            event_dict = event.model_dump(by_alias=True)
            await redis_client.publish_event(event_dict)
            EVENTS_PUBLISHED_TOTAL.inc()

            processing_time = (time.time() - start_time) * 1000

            return EventResponse(
                success=True,
                message="Event queued for processing",
                event_count=1,
                processing_time_ms=processing_time,
            )

        except Exception as e:
            logger.error(f"Failed to process event: {e}")
            processing_time = (time.time() - start_time) * 1000

            return EventResponse(
                success=False,
                message=f"Failed to process event: {str(e)}",
                event_count=0,
                processing_time_ms=processing_time,
            )

    async def process_events_batch(self, events: list[GenericCameraEvent]) -> EventResponse:
        """
        Process multiple camera events in batch

        Args:
            events: List of camera events

        Returns:
            EventResponse with processing status
        """
        start_time = time.time()

        try:
            # Convert events to dictionaries
            events_dicts = [event.model_dump(by_alias=True) for event in events]

            # Publish events to Redis Stream in batch
            count = await redis_client.publish_events_batch(events_dicts)
            EVENTS_PUBLISHED_TOTAL.inc(count)

            processing_time = (time.time() - start_time) * 1000

            return EventResponse(
                success=True,
                message=f"Batch of {count} events queued for processing",
                event_count=count,
                processing_time_ms=processing_time,
            )

        except Exception as e:
            logger.error(f"Failed to process batch: {e}")
            processing_time = (time.time() - start_time) * 1000

            return EventResponse(
                success=False,
                message=f"Failed to process batch: {str(e)}",
                event_count=0,
                processing_time_ms=processing_time,
            )

    async def get_queue_stats(self) -> dict[str, Any]:
        """
        Get statistics about the event queue

        Returns:
            Queue statistics
        """
        try:
            stream_info = await redis_client.get_stream_info()
            pending_count = await redis_client.get_pending_count()

            return {
                "stream_length": stream_info.get("length", 0),
                "pending_messages": pending_count,
                "last_generated_id": stream_info.get("last-generated-id", "N/A"),
                "groups": stream_info.get("groups", 0),
            }

        except Exception as e:
            logger.error(f"Failed to get queue stats: {e}")
            return {}


# Global event service instance
event_service = EventService()
