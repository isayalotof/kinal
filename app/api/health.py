"""
Health check endpoints
"""

import asyncio
import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Response, status

from app.core.clickhouse import clickhouse_client
from app.core.config import settings
from app.core.redis import redis_client

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """
    Basic health check endpoint

    Returns:
        Health status
    """
    return {
        "status": "healthy",
        "timestamp": datetime.now(UTC).isoformat(),
        "service": settings.app_name,
        "environment": settings.app_env,
    }


@router.get("/health/detailed")
async def detailed_health_check(response: Response):
    """
    Detailed health check with dependency status

    Returns:
        Detailed health status including all dependencies
    """
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now(UTC).isoformat(),
        "service": settings.app_name,
        "environment": settings.app_env,
        "dependencies": {},
    }

    # Check ClickHouse (sync client — run off the event loop)
    try:
        clickhouse_healthy = await asyncio.to_thread(clickhouse_client.health_check)
        health_status["dependencies"]["clickhouse"] = {
            "status": "healthy" if clickhouse_healthy else "unhealthy",
            "host": settings.clickhouse_host,
            "port": settings.clickhouse_port,
        }
    except Exception as e:
        logger.error(f"ClickHouse health check failed: {e}")
        health_status["dependencies"]["clickhouse"] = {"status": "unhealthy", "error": str(e)}

    # Check Redis
    try:
        redis_healthy = await redis_client.health_check()
        stream_info = await redis_client.get_stream_info()
        pending_count = await redis_client.get_pending_count()

        health_status["dependencies"]["redis"] = {
            "status": "healthy" if redis_healthy else "unhealthy",
            "host": settings.redis_host,
            "port": settings.redis_port,
            "stream_length": stream_info.get("length", 0),
            "pending_messages": pending_count,
        }
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        health_status["dependencies"]["redis"] = {"status": "unhealthy", "error": str(e)}

    # Overall status
    if any(dep["status"] == "unhealthy" for dep in health_status["dependencies"].values()):
        health_status["status"] = "unhealthy"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return health_status


@router.get("/ready")
async def readiness_check(response: Response):
    """
    Kubernetes-style readiness check

    Returns:
        Readiness status (503 when dependencies are unavailable)
    """
    try:
        clickhouse_healthy = await asyncio.to_thread(clickhouse_client.health_check)
        redis_healthy = await redis_client.health_check()

        if clickhouse_healthy and redis_healthy:
            return {"status": "ready"}

        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready"}

    except Exception as e:
        logger.error(f"Readiness check failed: {e}")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not ready", "error": str(e)}


@router.get("/live")
async def liveness_check():
    """
    Kubernetes-style liveness check

    Returns:
        Liveness status
    """
    return {"status": "alive"}
