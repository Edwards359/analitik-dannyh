from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Прокидывает X-Request-ID для корреляции логов и прокси."""

    async def dispatch(self, request: Request, call_next: Callable[[Request], Response]) -> Response:
        incoming = request.headers.get("X-Request-ID")
        request_id = incoming if incoming and incoming.strip() else uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Базовые заголовки для снижения риска XSS, clickjacking и утечки типа контента."""

    def __init__(self, app, *, csp: str | None = None) -> None:
        super().__init__(app)
        self._csp = csp

    async def dispatch(self, request: Request, call_next: Callable[[Request], Response]) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if self._csp:
            response.headers.setdefault("Content-Security-Policy", self._csp)
        return response


class BasicAuthMiddleware(BaseHTTPMiddleware):
    """Опциональная HTTP Basic аутентификация для всего приложения (кроме health)."""

    def __init__(self, app, *, username: str, password: str, exempt_paths: frozenset[str]) -> None:
        super().__init__(app)
        self._username = username
        self._password = password
        self._exempt_paths = exempt_paths

    async def dispatch(self, request: Request, call_next: Callable[[Request], Response]) -> Response:
        path = request.url.path
        if path in self._exempt_paths:
            return await call_next(request)

        auth = request.headers.get("Authorization")
        if not auth or not auth.startswith("Basic "):
            return self._challenge()

        import base64

        try:
            decoded = base64.b64decode(auth[6:].strip(), validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return self._challenge()

        if ":" not in decoded:
            return self._challenge()
        user, _, pwd = decoded.partition(":")
        ok_user = secrets.compare_digest(user, self._username)
        ok_pwd = secrets.compare_digest(pwd, self._password)
        if not (ok_user and ok_pwd):
            return self._challenge()

        return await call_next(request)

    def _challenge(self) -> PlainTextResponse:
        return PlainTextResponse(
            "Требуется аутентификация.",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Аналитик данных"'},
        )
