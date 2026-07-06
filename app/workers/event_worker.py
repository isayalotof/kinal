"""
Background worker for processing camera events from Redis Stream to ClickHouse
"""

import asyncio
import logging
import signal
import socket
import time
import uuid
from datetime import datetime
from typing import Any

from dateutil import parser as dateutil_parser

from app.core.clickhouse import clickhouse_client
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.metrics import (
    EVENTS_FAILED_TOTAL,
    EVENTS_PROCESSED_TOTAL,
    WORKER_BATCH_SIZE,
    WORKER_FLUSH_DURATION,
)
from app.core.redis import redis_client

configure_logging()
logger = logging.getLogger(__name__)


def _parse_datetime(value: Any) -> datetime:
    """Parse an event timestamp coming off the wire into a datetime"""
    if isinstance(value, datetime):
        return value
    if isinstance(value, int | float):
        return datetime.fromtimestamp(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return dateutil_parser.parse(value)
    raise ValueError(f"Cannot parse datetime from {value!r}")


def event_to_row(event: dict[str, Any]) -> dict[str, Any]:
    """Convert a queued event into a ClickHouse row.

    Raises ValueError when required fields are missing or malformed.
    """
    if not event.get("date_time") or not event.get("type_log") or not event.get("ip_cam"):
        raise ValueError("Event is missing required fields (date_time, type_log, ip_cam)")

    return {
        "date_time": _parse_datetime(event["date_time"]),
        "type_log": str(event["type_log"]),
        "ip_cam": str(event["ip_cam"]),
        "zone": event.get("zone"),
        "in_count": event.get("in") or 0,
        "out_count": event.get("out") or 0,
        "direction": event.get("direction"),
        "type_object": event.get("type_object") or [],
        "from_zone": event.get("from"),
        "to_zone": event.get("to"),
        "objects": event.get("objects") or "{}",
    }


class EventWorker:
    """Worker for processing events from Redis Stream to ClickHouse"""

    def __init__(self):
        self.running = False
        self.consumer_name = f"worker-{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
        self.batch: list[tuple[str, dict[str, Any]]] = []
        self.last_flush = time.monotonic()
        self.last_reclaim = 0.0
        self.processed_count = 0
        self.error_count = 0

    async def flush_batch(self):
        """Insert the accumulated batch into ClickHouse and acknowledge it.

        On failure the messages are left unacknowledged in the pending list;
        the periodic reclaim pass will retry them (or dead-letter after
        worker_max_retries deliveries).
        """
        if not self.batch:
            return

        batch, self.batch = self.batch, []
        self.last_flush = time.monotonic()

        rows: list[dict[str, Any]] = []
        row_ids: list[str] = []
        for message_id, event in batch:
            try:
                rows.append(event_to_row(event))
                row_ids.append(message_id)
            except (ValueError, TypeError, OverflowError) as e:
                # Malformed event: dead-letter so it doesn't block the stream
                logger.error(f"Malformed event {message_id}: {e}")
                EVENTS_FAILED_TOTAL.inc()
                self.error_count += 1
                await redis_client.dead_letter(
                    message_id,
                    {"payload": str(event)},
                    reason="malformed_event",
                )

        if not rows:
            return

        try:
            start = time.perf_counter()
            inserted = await asyncio.to_thread(clickhouse_client.insert_events, rows)
            WORKER_FLUSH_DURATION.observe(time.perf_counter() - start)
            WORKER_BATCH_SIZE.set(inserted)

            await redis_client.acknowledge(*row_ids)

            self.processed_count += inserted
            EVENTS_PROCESSED_TOTAL.inc(inserted)
            logger.info(f"Flushed {inserted} events to ClickHouse")

        except Exception as e:
            # Leave messages pending for retry via reclaim
            logger.error(f"Failed to flush batch of {len(rows)} events: {e}")
            EVENTS_FAILED_TOTAL.inc(len(rows))
            self.error_count += len(rows)

    def should_flush(self) -> bool:
        """Check if batch should be flushed"""
        if not self.batch:
            return False
        if len(self.batch) >= settings.worker_batch_size:
            return True
        return time.monotonic() - self.last_flush >= settings.worker_flush_interval

    async def reclaim_stale(self):
        """Pick up messages abandoned by dead consumers"""
        now = time.monotonic()
        # Run at most once per claim interval
        if now - self.last_reclaim < settings.worker_claim_min_idle_ms / 1000:
            return
        self.last_reclaim = now

        try:
            reclaimed = await redis_client.claim_stale_events(
                consumer_name=self.consumer_name,
                min_idle_ms=settings.worker_claim_min_idle_ms,
                max_retries=settings.worker_max_retries,
                count=settings.redis_batch_size,
            )
            if reclaimed:
                self.batch.extend(reclaimed)
        except Exception as e:
            logger.error(f"Failed to reclaim stale messages: {e}")

    async def run(self):
        """Main worker loop"""
        logger.info(f"Starting event worker: {self.consumer_name}")
        self.running = True

        # Initialize connections
        try:
            await asyncio.to_thread(clickhouse_client.connect)
            await redis_client.connect()
            logger.info("Worker connections established")
        except Exception as e:
            logger.error(f"Failed to initialize worker connections: {e}")
            raise

        try:
            while self.running:
                try:
                    # Consume events from Redis Stream
                    events = await redis_client.consume_events(
                        consumer_name=self.consumer_name,
                        count=settings.redis_batch_size,
                        block=settings.redis_block_time,
                    )

                    if events:
                        self.batch.extend(events)

                    await self.reclaim_stale()

                    if self.should_flush():
                        await self.flush_batch()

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
            await asyncio.to_thread(clickhouse_client.disconnect)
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
    if settings.worker_metrics_port:
        from prometheus_client import start_http_server

        start_http_server(settings.worker_metrics_port)
        logger.info(f"Worker metrics available on :{settings.worker_metrics_port}/metrics")

    worker = EventWorker()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, worker.stop)

    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
