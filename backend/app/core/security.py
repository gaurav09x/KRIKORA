"""Rate limiting, admin authorisation and simple in-memory request guards."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.errors import ForbiddenError


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float = 60.0) -> tuple[bool, int]:
        now = time.time()
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - window:
                q.popleft()
            if len(q) >= limit:
                retry = max(1, int(window - (now - q[0])))
                return False, retry
            q.append(now)
            if len(self._hits) > 5000:
                cutoff = now - window
                self._hits = defaultdict(deque, {k: v for k, v in self._hits.items() if v and v[-1] > cutoff})
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = RateLimiter()
COMMUNITY_WRITE_PREFIXES = ("/api/v1/community",)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        settings = get_settings()
        if request.method == "OPTIONS":
            return await call_next(request)
        path = request.url.path
        client = request.client.host if request.client else "unknown"
        limit = settings.rate_limit_per_minute
        bucket = f"api:{client}"
        if path.startswith(COMMUNITY_WRITE_PREFIXES) and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            limit = min(limit, 120)
            bucket = f"community:{client}"
        allowed, retry = rate_limiter.allow(bucket, limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "RATE_LIMITED", "message": "Too many requests. Slow down and retry.", "details": {"retry_after_seconds": retry}}},
                headers={"Retry-After": str(retry)},
            )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response


def require_admin(request: Request) -> None:
    settings = get_settings()
    token = request.headers.get("X-Admin-Token", "")
    if not settings.admin_token or token != settings.admin_token:
        raise ForbiddenError("Admin token is required for this operation")
