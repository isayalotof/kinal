"""
Prometheus metrics for the API and worker.

When the API runs with multiple uvicorn workers, set PROMETHEUS_MULTIPROC_DIR
to a writable directory (done in docker-compose.prod.yml) so /metrics
aggregates counters across all worker processes.
"""

import os
import time

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
    multiprocess,
)

# API metrics
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)
EVENTS_PUBLISHED_TOTAL = Counter(
    "events_published_total",
    "Events published to the message queue",
)

# Worker metrics
EVENTS_PROCESSED_TOTAL = Counter(
    "worker_events_processed_total",
    "Events successfully inserted into ClickHouse",
)
EVENTS_FAILED_TOTAL = Counter(
    "worker_events_failed_total",
    "Events that failed processing",
)
EVENTS_DEAD_LETTERED_TOTAL = Counter(
    "worker_events_dead_lettered_total",
    "Events moved to the dead-letter stream",
)
WORKER_BATCH_SIZE = Gauge(
    "worker_last_batch_size",
    "Size of the last batch flushed to ClickHouse",
)
WORKER_FLUSH_DURATION = Histogram(
    "worker_flush_duration_seconds",
    "Time to flush a batch to ClickHouse",
)


def setup_metrics(app: FastAPI) -> None:
    """Attach request metrics middleware and /metrics endpoint"""

    @app.middleware("http")
    async def track_requests(request: Request, call_next):
        # Skip self-measurement of the metrics endpoint
        if request.url.path == "/metrics":
            return await call_next(request)

        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start

        # Use route template (e.g. /api/events/{id}) to bound label cardinality
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)

        HTTP_REQUESTS_TOTAL.labels(
            method=request.method, path=path, status=response.status_code
        ).inc()
        HTTP_REQUEST_DURATION.labels(method=request.method, path=path).observe(elapsed)
        return response

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        if "PROMETHEUS_MULTIPROC_DIR" in os.environ:
            registry = CollectorRegistry()
            multiprocess.MultiProcessCollector(registry)
            payload = generate_latest(registry)
        else:
            payload = generate_latest()
        return Response(payload, media_type=CONTENT_TYPE_LATEST)
