from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from app.core.config import get_settings
from app.core.identifiers import MalformedIdError
from app.core.logging import configure_logging
from app.middleware.production import BasicAuthMiddleware, RequestIdMiddleware, SecurityHeadersMiddleware
from app.routes.actions import router as actions_router
from app.routes.chat import router as chat_router
from app.routes.health import router as health_router
from app.routes.pages import router as pages_router
from app.routes.upload import router as upload_router
from app.services.file_service import FileService

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    FileService(settings).ensure_storage()
    yield


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    docs_url="/docs" if settings.expose_openapi else None,
    redoc_url="/redoc" if settings.expose_openapi else None,
    openapi_url="/openapi.json" if settings.expose_openapi else None,
)

app.add_middleware(GZipMiddleware, minimum_size=800)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    SecurityHeadersMiddleware,
    csp=settings.content_security_policy,
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "HEAD", "OPTIONS"],
        allow_headers=["*"],
    )

if settings.trusted_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.trusted_hosts))

if settings.basic_auth_username and settings.basic_auth_password:
    app.add_middleware(
        BasicAuthMiddleware,
        username=settings.basic_auth_username,
        password=settings.basic_auth_password,
        exempt_paths=frozenset({"/health", "/ready"}),
    )

app.include_router(health_router)
app.include_router(pages_router)
app.include_router(chat_router)
app.include_router(upload_router)
app.include_router(actions_router)
app.mount("/static", StaticFiles(directory=str(settings.static_dir)), name="static")
app.mount("/storage", StaticFiles(directory=str(settings.storage_dir)), name="storage")


@app.exception_handler(MalformedIdError)
async def malformed_id_handler(request: Request, _: MalformedIdError) -> JSONResponse | HTMLResponse:
    detail = "Некорректный идентификатор или имя файла."
    if request.headers.get("HX-Request") == "true":
        return HTMLResponse(
            f'<div class="alert" role="alert"><p>{detail}</p></div>',
            status_code=400,
        )
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return HTMLResponse(
            f"<!DOCTYPE html><html lang=\"ru\"><meta charset=\"utf-8\"><title>400</title>"
            f"<body><p>{detail}</p></body></html>",
            status_code=400,
        )
    return JSONResponse({"detail": detail}, status_code=400)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> PlainTextResponse | JSONResponse:
    if isinstance(exc, HTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await request_validation_exception_handler(request, exc)
    logger.exception("Необработанная ошибка")
    if settings.debug_expose_errors:
        return PlainTextResponse(f"{type(exc).__name__}: {exc}", status_code=500)
    return PlainTextResponse("Внутренняя ошибка сервера.", status_code=500)
