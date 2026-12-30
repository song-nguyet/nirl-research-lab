"""Rate-limiting + audit-logging middleware (in-process, dependency-free).

Rate limit: fixed window per (client IP) — default from env
NIRL_RATE_LIMIT_PER_MINUTE (120). Exceeding it returns a structured 429.
Note: in-process state; behind multiple workers use a shared limiter
(e.g. Redis / reverse-proxy limit) — documented limitation.

Audit: every /api/v1 request except health is written to audit_events
(actor resolved from the Bearer token when present, never the token).
Audit-write failures never break the response.
"""
from __future__ import annotations

import os
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from ..database.models import AuditEvent
from .security import authenticate


def structured_error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status,
                        content={"error": {"code": code, "message": message}})


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limit_per_minute: int | None = None):
        super().__init__(app)
        if limit_per_minute is None:
            limit_per_minute = int(os.environ.get("NIRL_RATE_LIMIT_PER_MINUTE", "120"))
        self.limit = max(1, limit_per_minute)
        self._hits: dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window = self._hits[client]
        while window and window[0] <= now - 60.0:
            window.popleft()
        if len(window) >= self.limit:
            return structured_error(429, "rate_limited",
                                    f"rate limit exceeded ({self.limit}/minute)")
        window.append(now)
        return await call_next(request)


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path.startswith("/api/v1") and not path.endswith("/health"):
            try:
                factory = request.app.state.session_factory
                with factory() as session:
                    principal = authenticate(
                        session, request.headers.get("authorization"),
                        env_token=getattr(request.app.state, "api_token", None))
                    session.add(AuditEvent(
                        actor=principal.username if principal else "anonymous",
                        role=principal.role if principal else None,
                        action=f"{request.method} {path}",
                        resource=path, method=request.method, path=path,
                        status_code=response.status_code,
                        ip_address=request.client.host if request.client else None))
                    session.commit()
            except Exception:
                pass  # audit must never break the API response
        return response
