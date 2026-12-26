"""Lightweight sliding-window IP rate limiter middleware for FastAPI.

Applies stricter limits on auth and document upload routes to protect against
credential stuffing and excessive OCR/LLM calls. Returns HTTP 429 with
`Retry-After` header when exceeded.
"""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        *,
        default_limit: int | None = None,
        auth_limit: int | None = None,
        upload_limit: int | None = None,
        window_seconds: int = 60,
    ) -> None:
        super().__init__(app)
        self.window = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", str(window_seconds)))
        self.default_limit = int(
            os.getenv("RATE_LIMIT_PER_MIN", str(default_limit or 120))
        )
        self.auth_limit = int(
            os.getenv("RATE_LIMIT_AUTH_PER_MIN", str(auth_limit or 20))
        )
        self.upload_limit = int(
            os.getenv("RATE_LIMIT_UPLOAD_PER_MIN", str(upload_limit or 15))
        )
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _limit_for(self, path: str, method: str) -> tuple[str, int]:
        if path.startswith("/api/auth/login") or path.startswith("/api/auth/register"):
            return "auth", self.auth_limit
        if path == "/api/cases" and method == "POST":
            return "upload", self.upload_limit
        return "default", self.default_limit

    async def dispatch(self, request: Request, call_next):
        if os.getenv("RATE_LIMIT_DISABLED", "").lower() == "true":
            return await call_next(request)
        if request.url.path == "/api/health":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        bucket_name, limit = self._limit_for(request.url.path, request.method)
        key = f"{bucket_name}:{client_ip}"
        now = time.monotonic()
        cutoff = now - self.window

        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(self.window - (now - q[0])))
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": (
                            f"Too many requests ({bucket_name} limit: {limit}/{self.window}s). "
                            f"Please retry in {retry_after}s."
                        )
                    },
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

        return await call_next(request)
