"""
API authentication.

When settings.api_key is set, all /api endpoints require the X-API-Key header.
When it is not set (e.g. local development), authentication is disabled.
"""

import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.core.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(api_key: str | None = Security(api_key_header)) -> None:
    """FastAPI dependency enforcing the configured API key"""
    if settings.api_key is None:
        return

    if api_key is None or not secrets.compare_digest(api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
