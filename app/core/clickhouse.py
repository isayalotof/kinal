"""
ClickHouse database connection and operations
"""

import logging
import threading
from typing import Any

import clickhouse_connect
from clickhouse_connect.driver import Client

from app.core.config import settings

logger = logging.getLogger(__name__)

# Columns inserted into camera_events, in a fixed order
EVENT_COLUMNS = [
    "date_time",
    "type_log",
    "ip_cam",
    "zone",
    "in_count",
    "out_count",
    "direction",
    "type_object",
    "from_zone",
    "to_zone",
    "objects",
]


class ClickHouseClient:
    """ClickHouse client wrapper (HTTP interface via clickhouse-connect)"""

    def __init__(self):
        self._client: Client | None = None
        self._lock = threading.Lock()

    def connect(self):
        """Establish connection to ClickHouse"""
        try:
            self._client = clickhouse_connect.get_client(
                host=settings.clickhouse_host,
                port=settings.clickhouse_port,
                username=settings.clickhouse_user,
                password=settings.clickhouse_password,
                database=settings.clickhouse_database,
                secure=settings.clickhouse_secure,
                connect_timeout=settings.connection_timeout,
            )
            logger.info(
                "Connected to ClickHouse at %s:%s",
                settings.clickhouse_host,
                settings.clickhouse_port,
            )
        except Exception as e:
            logger.error(f"Failed to connect to ClickHouse: {e}")
            raise

    def disconnect(self):
        """Close ClickHouse connection"""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("Disconnected from ClickHouse")

    @property
    def client(self) -> Client:
        """Get ClickHouse client, connecting lazily if needed"""
        if not self._client:
            with self._lock:
                if not self._client:
                    self.connect()
        return self._client

    def insert_events(self, events: list[dict[str, Any]]) -> int:
        """
        Insert camera events in batch

        Args:
            events: List of event dictionaries with EVENT_COLUMNS keys

        Returns:
            Number of inserted events
        """
        if not events:
            return 0

        try:
            data = [[event.get(col) for col in EVENT_COLUMNS] for event in events]

            self.client.insert("camera_events", data, column_names=EVENT_COLUMNS)

            logger.info(f"Inserted {len(events)} events into ClickHouse")
            return len(events)

        except Exception as e:
            logger.error(f"Failed to insert events: {e}")
            raise

    @staticmethod
    def _build_filters(
        camera_ip: str | None = None,
        event_type: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> tuple[str, dict[str, Any]]:
        """Build a parameterized WHERE clause from optional filters"""
        clauses = []
        params: dict[str, Any] = {}

        if camera_ip:
            clauses.append("ip_cam = {camera_ip:String}")
            params["camera_ip"] = camera_ip
        if event_type:
            clauses.append("type_log = {event_type:String}")
            params["event_type"] = event_type
        if start_time:
            clauses.append("date_time >= parseDateTimeBestEffort({start_time:String})")
            params["start_time"] = start_time
        if end_time:
            clauses.append("date_time <= parseDateTimeBestEffort({end_time:String})")
            params["end_time"] = end_time

        return " AND ".join(clauses) if clauses else "1=1", params

    def get_event_stats(
        self,
        start_time: str | None = None,
        end_time: str | None = None,
        camera_ip: str | None = None,
    ) -> dict[str, Any]:
        """
        Get event statistics

        Args:
            start_time: Start timestamp (ISO format)
            end_time: End timestamp (ISO format)
            camera_ip: Filter by camera IP

        Returns:
            Statistics dictionary
        """
        where_clause, params = self._build_filters(
            camera_ip=camera_ip, start_time=start_time, end_time=end_time
        )

        summary_query = f"""
        SELECT
            count() AS total_events,
            uniq(ip_cam) AS unique_cameras,
            min(date_time) AS first_event,
            max(date_time) AS last_event
        FROM camera_events
        WHERE {where_clause}
        """

        by_type_query = f"""
        SELECT type_log, count() AS count
        FROM camera_events
        WHERE {where_clause}
        GROUP BY type_log
        ORDER BY count DESC
        """

        try:
            summary = self.client.query(summary_query, parameters=params)
            by_type = self.client.query(by_type_query, parameters=params)

            stats: dict[str, Any] = {}
            if summary.row_count > 0:
                row = summary.first_row
                stats = {
                    "total_events": row[0],
                    "unique_cameras": row[1],
                    "first_event": row[2],
                    "last_event": row[3],
                }
            stats["events_by_type"] = {row[0]: row[1] for row in by_type.result_rows}
            return stats
        except Exception as e:
            logger.error(f"Failed to get event stats: {e}")
            raise

    def get_events(
        self,
        limit: int = 100,
        offset: int = 0,
        camera_ip: str | None = None,
        event_type: str | None = None,
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Query camera events with filters

        Args:
            limit: Maximum number of events to return
            offset: Number of events to skip
            camera_ip: Filter by camera IP
            event_type: Filter by event type
            start_time: Start timestamp
            end_time: End timestamp

        Returns:
            List of events
        """
        where_clause, params = self._build_filters(
            camera_ip=camera_ip,
            event_type=event_type,
            start_time=start_time,
            end_time=end_time,
        )
        params["limit"] = int(limit)
        params["offset"] = int(offset)

        query = f"""
        SELECT *
        FROM camera_events
        WHERE {where_clause}
        ORDER BY date_time DESC
        LIMIT {{limit:UInt32}}
        OFFSET {{offset:UInt32}}
        """

        try:
            result = self.client.query(query, parameters=params)
            return list(result.named_results())
        except Exception as e:
            logger.error(f"Failed to query events: {e}")
            raise

    def health_check(self) -> bool:
        """Check if ClickHouse is healthy"""
        try:
            result = self.client.query("SELECT 1")
            return result.first_row[0] == 1
        except Exception as e:
            logger.error(f"ClickHouse health check failed: {e}")
            return False


# Global ClickHouse client instance
clickhouse_client = ClickHouseClient()
