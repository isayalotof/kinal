"""
Background worker for processing camera events from Redis Stream to ClickHouse
"""
import asyncio
import signal
import logging
import time
from typing import List, Tuple, Dict, Any
import socket

from app.core.config import settings
from app.core.redis import redis_client
from app.core.clickhouse import clickhouse_client

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EventWorker:
    """Worker for processing events from Redis Stream to ClickHouse"""

    def __init__(self):
        self.running = False
        self.consumer_name = f"worker-{socket.gethostname()}-{int(time.time())}"
        self.batch = []
        self.last_flush = time.time()
        self.processed_count = 0
        self.error_count = 0

    async def process_events_batch(self, events: List[Tuple[str, Dict[str, Any]]]):
        """
        Process a batch of events and insert into ClickHouse

        Args:
            events: List of (message_id, event_dict) tuples
        """
        if not events:
            return

        try:
            # Extract message IDs and event data
            message_ids = [msg_id for msg_id, _ in events]
            events_data = []

            for _, event in events:
                # Convert event to ClickHouse format
                event_dict = {
                    'date_time': event.get('date_time'),
                    'type_log': event.get('type_log'),
                    'ip_cam': event.get('ip_cam'),
                    'zone': event.get('zone'),
                    'in_count': event.get('in', 0) or 0,
                    'out_count': event.get('out', 0) or 0,
                    'direction': event.get('direction'),
                    'type_object': event.get('type_object', []),
                    'from_zone': event.get('from'),
                    'to_zone': event.get('to'),
                    'objects': event.get('objects', '{}')
                }
                events_data.append(event_dict)

            # Insert into ClickHouse
            inserted_count = clickhouse_client.insert_events(events_data)
            logger.info(f"Inserted {inserted_count} events into ClickHouse")

            # Acknowledge messages in Redis
            await redis_client.acknowledge(*message_ids)
            logger.debug(f"Acknowledged {len(message_ids)} messages")

            self.processed_count += len(events)

        except Exception as e:
            logger.error(f"Error processing batch: {e}")
            self.error_count += len(events)
            # Don't acknowledge messages on error - they will be retried

    async def flush_batch(self):
        """Flush accumulated batch to ClickHouse"""
        if not self.batch:
            return

        try:
            await self.process_events_batch(self.batch)
            self.batch = []
            self.last_flush = time.time()
        except Exception as e:
            logger.error(f"Error flushing batch: {e}")

    async def should_flush(self) -> bool:
        """Check if batch should be flushed"""
        batch_size_reached = len(self.batch) >= settings.worker_batch_size
        time_elapsed = time.time() - self.last_flush >= settings.worker_flush_interval
        return batch_size_reached or (time_elapsed and len(self.batch) > 0)

    async def run(self):
        """Main worker loop"""
        logger.info(f"Starting event worker: {self.consumer_name}")
        self.running = True

        # Initialize connections
        try:
            clickhouse_client.connect()
            await redis_client.connect()
            logger.info("Worker connections established")
        except Exception as e:
            logger.error(f"Failed to initialize worker connections: {e}")
            return

        try:
            while self.running:
                try:
                    # Consume events from Redis Stream
                    events = await redis_client.consume_events(
                        consumer_name=self.consumer_name,
                        count=settings.redis_batch_size,
                        block=settings.redis_block_time
                    )

                    if events:
                        logger.info(f"Consumed {len(events)} events from stream")
                        self.batch.extend(events)

                    # Check if we should flush
                    if await self.should_flush():
                        await self.flush_batch()

                    # Log stats periodically
                    if self.processed_count % 1000 == 0 and self.processed_count > 0:
                        logger.info(
                            f"Worker stats - Processed: {self.processed_count}, "
                            f"Errors: {self.error_count}"
                        )

                except asyncio.CancelledError:
                    logger.info("Worker cancelled")
                    break
                except Exception as e:
                    logger.error(f"Error in worker loop: {e}")
                    await asyncio.sleep(1)  # Brief pause before retrying

        finally:
            # Flush remaining events
            if self.batch:
                logger.info(f"Flushing {len(self.batch)} remaining events")
                await self.flush_batch()

            # Cleanup
            clickhouse_client.disconnect()
            await redis_client.disconnect()
            logger.info(
                f"Worker stopped - Total processed: {self.processed_count}, "
                f"Errors: {self.error_count}"
            )

    def stop(self):
        """Stop the worker gracefully"""
        logger.info("Stopping worker...")
        self.running = False


async def main():
    """Main entry point for the worker"""
    worker = EventWorker()

    # Setup signal handlers for graceful shutdown
    def signal_handler(sig, frame):
        logger.info(f"Received signal {sig}")
        worker.stop()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        await worker.run()
    except KeyboardInterrupt:
        logger.info("Worker interrupted by user")
    except Exception as e:
        logger.error(f"Worker crashed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
