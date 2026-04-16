from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


def _probe_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".write_probe_tmp"
        probe.write_bytes(b"ok")
        probe.unlink(missing_ok=True)
        return True
    except OSError as exc:
        logger.warning("Storage probe failed for %s: %s", directory, exc)
        return False


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness: процесс жив, маршрут отвечает (для балансировщика / Docker HEALTHCHECK)."""
    return {"status": "ok"}


@router.get("/ready")
async def ready() -> JSONResponse:
    """Readiness: каталоги загрузок и результатов доступны на запись."""
    settings = get_settings()
    upload_ok = _probe_writable(settings.upload_dir)
    output_ok = _probe_writable(settings.output_dir)
    if upload_ok and output_ok:
        return JSONResponse({"status": "ready", "uploads": True, "outputs": True})
    return JSONResponse(
        {
            "status": "not_ready",
            "uploads": upload_ok,
            "outputs": output_ok,
        },
        status_code=503,
    )
