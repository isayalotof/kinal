"""
Redis connection and message queue operations
"""

import json
import logging
from typing import Any

import redis.asyncio as aioredis
from redis.asyncio import Redis
from redis.exceptions import ResponseError

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client wrapper for message queue operations"""

    def __init__(self):
        self._redis: Redis | None = None

    async def connect(self):
        """Establish connection to Redis"""
        try:
            self._redis = aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=settings.max_connections,
            )
            await self._redis.ping()
            logger.info(f"Connected to Redis at {settings.redis_host}:{settings.redis_port}")

            # Create consumer group if it doesn't exist
            try:
                await self._redis.xgroup_create(
                    name=settings.redis_stream_name,
                    groupname=settings.redis_consumer_group,
                    id="0",
                    mkstream=True,
                )
                logger.info(f"Created consumer group '{settings.redis_consumer_group}'")
            except ResponseError as e:
                if "BUSYGROUP" not in str(e):
                    raise
                logger.info(f"Consumer group '{settings.redis_consumer_group}' already exists")

        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def disconnect(self):
        """Close Redis connection"""
        if self._redis:
            await self._redis.aclose()
            self._redis = None
            logger.info("Disconnected from Redis")

    @property
    def redis(self) -> Redis:
        """Get Redis client"""
        if not self._redis:
            raise RuntimeError("Redis client not connected. Call connect() first.")
        return self._redis

    async def publish_event(self, event: dict[str, Any]) -> str:
        """
        Publish event to Redis Stream

        Args:
            event: Event dictionary

        Returns:
            Message ID
        """
        try:
            # Serialize event to JSON
            event_data = {"payload": json.dumps(event, default=str)}

            message_id = await self.redis.xadd(
                name=settings.redis_stream_name,
                fields=event_data,
                maxlen=settings.redis_stream_maxlen,
                approximate=True,  # Use approximate trimming for performance
            )

            return message_id
        except Exception as e:
            logger.error(f"Failed to publish event: {e}")
            raise

    async def publish_events_batch(self, events: list[dict[str, Any]]) -> int:
        """
        Publish multiple events in a pipeline for better performance

        Args:
            events: List of event dictionaries

        Returns:
            Number of published events
        """
        try:
            async with self.redis.pipeline(transaction=False) as pipe:
                for event in events:
                    event_data = {"payload": json.dumps(event, default=str)}
                    pipe.xadd(
                        name=settings.redis_stream_name,
                        fields=event_data,
                        maxlen=settings.redis_stream_maxlen,
                        approximate=True,
                    )

                await pipe.execute()

            logger.debug(f"Published {len(events)} events to Redis Stream")
            return len(events)

        except Exception as e:
            logger.error(f"Failed to publish batch: {e}")
            raise

    async def consume_events(
        self, consumer_name: str, count: int = 100, block: int = 5000
    ) -> list[tuple[str, dict[str, Any]]]:
        """
        Consume events from Redis Stream

        Args:
            consumer_name: Name of the consumer
            count: Number of messages to read
            block: Block time in milliseconds

        Returns:
            List of (message_id, event) tuples
        """
        try:
            messages = await self.redis.xreadgroup(
                groupname=settings.redis_consumer_group,
                consumername=consumer_name,
                streams={settings.redis_stream_name: ">"},
                count=count,
                block=block,
            )

            events = []
            if messages:
                for _stream_name, stream_messages in messages:
                    for message_id, data in stream_messages:
                        parsed = self._parse_message(message_id, data)
                        if parsed is not None:
                            events.append((message_id, parsed))
                        else:
                            # Poison message: dead-letter and acknowledge to skip it
                            await self.dead_letter(message_id, data, reason="invalid_json")

            return events

        except Exception as e:
            logger.error(f"Failed to consume events: {e}")
            raise

    @staticmethod
    def _parse_message(message_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        """Parse a stream message payload; returns None when malformed"""
        try:
            return json.loads(data["payload"])
        except (KeyError, json.JSONDecodeError) as e:
            logger.error(f"Failed to decode event {message_id}: {e}")
            return None

    async def claim_stale_events(
        self,
        consumer_name: str,
        min_idle_ms: int,
        max_retries: int,
        count: int = 100,
    ) -> list[tuple[str, dict[str, Any]]]:
        """
        Reclaim messages stuck in other consumers' pending lists.

        Messages that exceeded max_retries deliveries are moved to the
        dead-letter stream; the rest are claimed by this consumer and
        returned for reprocessing.

        Args:
            consumer_name: Name of this consumer
            min_idle_ms: Minimum idle time before a message is considered stale
            max_retries: Delivery attempts before dead-lettering
            count: Maximum number of pending entries to inspect

        Returns:
            List of (message_id, event) tuples to reprocess
        """
        try:
            pending = await self.redis.xpending_range(
                name=settings.redis_stream_name,
                groupname=settings.redis_consumer_group,
                min="-",
                max="+",
                count=count,
                idle=min_idle_ms,
            )
        except ResponseError as e:
            logger.error(f"Failed to inspect pending entries: {e}")
            return []

        if not pending:
            return []

        exhausted_ids = [p["message_id"] for p in pending if p["times_delivered"] >= max_retries]
        retry_ids = [p["message_id"] for p in pending if p["times_delivered"] < max_retries]

        events: list[tuple[str, dict[str, Any]]] = []

        if exhausted_ids:
            claimed = await self.redis.xclaim(
                settings.redis_stream_name,
                settings.redis_consumer_group,
                consumer_name,
                min_idle_time=min_idle_ms,
                message_ids=exhausted_ids,
            )
            for message_id, data in claimed:
                await self.dead_letter(message_id, data, reason="max_retries_exceeded")
            logger.warning(f"Dead-lettered {len(claimed)} messages after max retries")

        if retry_ids:
            claimed = await self.redis.xclaim(
                settings.redis_stream_name,
                settings.redis_consumer_group,
                consumer_name,
                min_idle_time=min_idle_ms,
                message_ids=retry_ids,
            )
            for message_id, data in claimed:
                parsed = self._parse_message(message_id, data)
                if parsed is not None:
                    events.append((message_id, parsed))
                else:
                    await self.dead_letter(message_id, data, reason="invalid_json")
            if claimed:
                logger.info(f"Reclaimed {len(claimed)} stale messages for reprocessing")

        return events

    async def dead_letter(self, message_id: str, data: dict[str, Any], reason: str):
        """Move a message to the dead-letter stream and acknowledge it"""
        try:
            fields = dict(data)
            fields["original_id"] = message_id
            fields["reason"] = reason
            await self.redis.xadd(
                name=settings.redis_dead_letter_stream,
                fields=fields,
                maxlen=settings.redis_stream_maxlen,
                approximate=True,
            )
            await self.acknowledge(message_id)
        except Exception as e:
            logger.error(f"Failed to dead-letter message {message_id}: {e}")

    async def acknowledge(self, *message_ids: str):
        """
        Acknowledge processed messages

        Args:
            message_ids: Message IDs to acknowledge
        """
        try:
            if message_ids:
                await self.redis.xack(
                    settings.redis_stream_name, settings.redis_consumer_group, *message_ids
                )
        except Exception as e:
            logger.error(f"Failed to acknowledge messages: {e}")
            raise

    async def get_stream_info(self) -> dict[str, Any]:
        """Get information about the stream"""
        try:
            info = await self.redis.xinfo_stream(settings.redis_stream_name)
            return info
        except Exception as e:
            logger.error(f"Failed to get stream info: {e}")
            return {}

    async def get_pending_count(self) -> int:
        """Get number of pending messages in the consumer group"""
        try:
            pending = await self.redis.xpending(
                settings.redis_stream_name, settings.redis_consumer_group
            )
            return pending["pending"] if pending else 0
        except Exception as e:
            logger.error(f"Failed to get pending count: {e}")
            return 0

    async def health_check(self) -> bool:
        """Check if Redis is healthy"""
        try:
            await self.redis.ping()
            return True
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return False


# Global Redis client instance
redis_client = RedisClient()
