"""
ClickHouse database connection and operations
"""
import clickhouse_connect
from clickhouse_connect.driver import Client
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


class ClickHouseClient:
    """ClickHouse client wrapper with connection pooling"""

    def __init__(self):
        self._client: Optional[Client] = None

    def connect(self):
        """Establish connection to ClickHouse"""
        try:
            self._client = clickhouse_connect.get_client(
                host=settings.clickhouse_host,
                port=settings.clickhouse_port,
                username=settings.clickhouse_user,
                password=settings.clickhouse_password,
                database=settings.clickhouse_database,
                connect_timeout=settings.connection_timeout,
            )
            logger.info(f"Connected to ClickHouse at {settings.clickhouse_host}:{settings.clickhouse_port}")
        except Exception as e:
            logger.error(f"Failed to connect to ClickHouse: {e}")
            raise

    def disconnect(self):
        """Close ClickHouse connection"""
        if self._client:
            self._client.close()
            logger.info("Disconnected from ClickHouse")

    @property
    def client(self) -> Client:
        """Get ClickHouse client"""
        if not self._client:
            self.connect()
        return self._client

    def insert_events(self, events: List[Dict[str, Any]]) -> int:
        """
        Insert camera events in batch

        Args:
            events: List of event dictionaries

        Returns:
            Number of inserted events
        """
        if not events:
            return 0

        try:
            # Prepare data for insertion
            columns = list(events[0].keys())
            data = [list(event.values()) for event in events]

            self.client.insert(
                'camera_events',
                data,
                column_names=columns
            )

            logger.info(f"Inserted {len(events)} events into ClickHouse")
            return len(events)

        except Exception as e:
            logger.error(f"Failed to insert events: {e}")
            raise

    def get_event_stats(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        camera_ip: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get event statistics

        Args:
            start_time: Start timestamp (ISO format)
            end_time: End timestamp (ISO format)
            camera_ip: Filter by camera IP

        Returns:
            Statistics dictionary
        """
        where_clauses = []

        if start_time:
            where_clauses.append(f"date_time >= '{start_time}'")
        if end_time:
            where_clauses.append(f"date_time <= '{end_time}'")
        if camera_ip:
            where_clauses.append(f"ip_cam = '{camera_ip}'")

        where_clause = " AND ".join(where_clauses) if where_clauses else "1=1"

        query = f"""
        SELECT
            count() as total_events,
            uniq(ip_cam) as unique_cameras,
            min(date_time) as first_event,
            max(date_time) as last_event,
            groupArray((type_log, count)) as events_by_type
        FROM (
            SELECT
                type_log,
                count() as count
            FROM camera_events
            WHERE {where_clause}
            GROUP BY type_log
        )
        """

        try:
            result = self.client.query(query)
            return result.first_row if result.row_count > 0 else {}
        except Exception as e:
            logger.error(f"Failed to get event stats: {e}")
            raise

    def get_events(
        self,
        limit: int = 100,
        offset: int = 0,
        camera_ip: Optional[str] = None,
        event_type: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None
    ) -> List[Dict[str, Any]]:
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
        where_clauses = []

        if camera_ip:
            where_clauses.append(f"ip_cam = '{camera_ip}'")
        if event_type:
            where_clauses.append(f"type_log = '{event_type}'")
        if start_time:
            where_clauses.append(f"date_time >= '{start_time}'")
        if end_time:
            where_clauses.append(f"date_time <= '{end_time}'")

        where_clause = " AND ".join(where_clauses) if where_clauses else "1=1"

        query = f"""
        SELECT *
        FROM camera_events
        WHERE {where_clause}
        ORDER BY date_time DESC
        LIMIT {limit}
        OFFSET {offset}
        """

        try:
            result = self.client.query(query)
            return result.named_results()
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
