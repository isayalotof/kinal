"""
Redis connection and message queue operations
"""
import redis.asyncio as aioredis
from redis.asyncio import Redis
from typing import Optional, List, Dict, Any
import json
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisClient:
    """Redis client wrapper for message queue operations"""

    def __init__(self):
        self._redis: Optional[Redis] = None

    async def connect(self):
        """Establish connection to Redis"""
        try:
            self._redis = await aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=settings.max_connections
            )
            await self._redis.ping()
            logger.info(f"Connected to Redis at {settings.redis_host}:{settings.redis_port}")

            # Create consumer group if it doesn't exist
            try:
                await self._redis.xgroup_create(
                    name=settings.redis_stream_name,
                    groupname=settings.redis_consumer_group,
                    id='0',
                    mkstream=True
                )
                logger.info(f"Created consumer group '{settings.redis_consumer_group}'")
            except aioredis.ResponseError as e:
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
            logger.info("Disconnected from Redis")

    @property
    def redis(self) -> Redis:
        """Get Redis client"""
        if not self._redis:
            raise RuntimeError("Redis client not connected. Call connect() first.")
        return self._redis

    async def publish_event(self, event: Dict[str, Any]) -> str:
        """
        Publish event to Redis Stream

        Args:
            event: Event dictionary

        Returns:
            Message ID
        """
        try:
            # Serialize event to JSON
            event_data = {
                'payload': json.dumps(event, default=str)
            }

            message_id = await self.redis.xadd(
                name=settings.redis_stream_name,
                fields=event_data,
                maxlen=1000000,  # Keep last 1M messages
                approximate=True  # Use approximate trimming for performance
            )

            return message_id
        except Exception as e:
            logger.error(f"Failed to publish event: {e}")
            raise

    async def publish_events_batch(self, events: List[Dict[str, Any]]) -> int:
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
                    event_data = {
                        'payload': json.dumps(event, default=str)
                    }
                    pipe.xadd(
                        name=settings.redis_stream_name,
                        fields=event_data,
                        maxlen=1000000,
                        approximate=True
                    )

                await pipe.execute()

            logger.info(f"Published {len(events)} events to Redis Stream")
            return len(events)

        except Exception as e:
            logger.error(f"Failed to publish batch: {e}")
            raise

    async def consume_events(
        self,
        consumer_name: str,
        count: int = 100,
        block: int = 5000
    ) -> List[tuple[str, Dict[str, Any]]]:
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
                streams={settings.redis_stream_name: '>'},
                count=count,
                block=block
            )

            events = []
            if messages:
                for stream_name, stream_messages in messages:
                    for message_id, data in stream_messages:
                        try:
                            event = json.loads(data['payload'])
                            events.append((message_id, event))
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to decode event {message_id}: {e}")
                            # Acknowledge invalid message to skip it
                            await self.acknowledge(message_id)

            return events

        except Exception as e:
            logger.error(f"Failed to consume events: {e}")
            raise

    async def acknowledge(self, *message_ids: str):
        """
        Acknowledge processed messages

        Args:
            message_ids: Message IDs to acknowledge
        """
        try:
            if message_ids:
                await self.redis.xack(
                    settings.redis_stream_name,
                    settings.redis_consumer_group,
                    *message_ids
                )
        except Exception as e:
            logger.error(f"Failed to acknowledge messages: {e}")
            raise

    async def get_stream_info(self) -> Dict[str, Any]:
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
                settings.redis_stream_name,
                settings.redis_consumer_group
            )
            return pending['pending'] if pending else 0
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
