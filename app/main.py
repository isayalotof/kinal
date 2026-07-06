"""
FastAPI application entry point
"""

import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import events, health
from app.core.clickhouse import clickhouse_client
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.metrics import setup_metrics
from app.core.redis import redis_client

configure_logging()
logger = logging.getLogger(__name__)

API_VERSION = "1.0.0"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan context manager
    Handles startup and shutdown events
    """
    # Startup
    logger.info(f"Starting {settings.app_name} in {settings.app_env} mode")

    if settings.is_production and not settings.api_key:
        logger.warning("API_KEY is not set in production: /api endpoints are unauthenticated")

    try:
        clickhouse_client.connect()
        logger.info("ClickHouse connection established")

        await redis_client.connect()
        logger.info("Redis connection established")

    except Exception as e:
        logger.error(f"Failed to initialize connections: {e}")
        raise

    yield

    # Shutdown
    logger.info("Shutting down application")
    try:
        clickhouse_client.disconnect()
        await redis_client.disconnect()
        logger.info("All connections closed")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# Create FastAPI application
app = FastAPI(
    title="Surveillance Event System",
    description="Event-driven surveillance system for processing camera events",
    version=API_VERSION,
    lifespan=lifespan,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url="/api/redoc" if not settings.is_production else None,
    openapi_url="/api/openapi.json" if not settings.is_production else None,
)

# CORS: only enabled when origins are explicitly configured
if settings.cors_origins_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )

# Prometheus metrics middleware + /metrics endpoint
setup_metrics(app)

# Include routers
app.include_router(health.router)
app.include_router(events.router, prefix="/api")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": settings.app_name,
        "version": API_VERSION,
        "environment": settings.app_env,
        "timestamp": datetime.now(UTC).isoformat(),
        "docs": "/api/docs" if not settings.is_production else None,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        workers=1 if settings.debug else settings.api_workers,
    )
