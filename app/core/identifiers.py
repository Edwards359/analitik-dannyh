from __future__ import annotations

import re
from pathlib import Path

_HEX32 = re.compile(r"^[0-9a-f]{32}$")
_ARTIFACT_BASENAME = re.compile(
    r"^[0-9a-f]{32}__[A-Za-z0-9._-]+\.(?:png|docx|md|pdf)\Z",
    re.IGNORECASE,
)


class MalformedIdError(ValueError):
    """Некорректный идентификатор ресурса (ожидается 32 hex-символа UUID без дефисов)."""


def require_hex32(value: str, *, field: str = "id") -> str:
    normalized = (value or "").strip().lower()
    if not _HEX32.match(normalized):
        raise MalformedIdError(field)
    return normalized


def validate_artifact_basename(name: str) -> str:
    candidate = (name or "").strip()
    if not candidate or not _ARTIFACT_BASENAME.match(candidate):
        raise MalformedIdError("artifact_name")
    if ".." in candidate or "/" in candidate or "\\" in candidate:
        raise MalformedIdError("artifact_name")
    return candidate


def resolve_output_artifact(base_dir: Path, artifact_name: str) -> Path:
    """Путь к файлу внутри base_dir; защита от обхода каталога."""
    basename = validate_artifact_basename(artifact_name)
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / basename).resolve()
    if not candidate.is_relative_to(base_resolved):
        raise MalformedIdError("artifact_path")
    return candidate
