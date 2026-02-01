from fastapi import Request, HTTPException, status
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
from config import get_settings

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Middleware to validate API key for protected endpoints"""

    # Paths that don't require authentication
    PUBLIC_PATHS = {"/", "/health", "/docs", "/openapi.json", "/redoc"}

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()

        # Skip auth in development if no API key is configured
        if not settings.is_production and not settings.api_key:
            return await call_next(request)

        # Skip auth for public paths
        if request.url.path in self.PUBLIC_PATHS:
            return await call_next(request)

        # Skip auth for WebSocket upgrade requests (they'll be validated in the endpoint)
        if request.headers.get("upgrade", "").lower() == "websocket":
            return await call_next(request)

        # Validate API key for all other /api/* paths
        if request.url.path.startswith("/api/"):
            api_key = request.headers.get("X-API-Key")

            if not api_key:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Missing API key. Provide X-API-Key header.",
                )

            if api_key != settings.api_key:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid API key",
                )

        return await call_next(request)


async def validate_api_key_websocket(api_key: str | None) -> bool:
    """Validate API key for WebSocket connections"""
    settings = get_settings()

    # Skip validation in development if no API key configured
    if not settings.is_production and not settings.api_key:
        return True

    if not api_key:
        return False

    return api_key == settings.api_key
