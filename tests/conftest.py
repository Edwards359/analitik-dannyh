from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import Settings, get_settings  # noqa: E402


def _build_settings(tmp_path: Path, **overrides) -> Settings:
    base = get_settings()
    defaults = dict(
        upload_dir=tmp_path / "uploads",
        output_dir=tmp_path / "outputs",
        storage_dir=tmp_path,
        max_file_size="10MB",
        max_file_size_bytes=10 * 1024 * 1024,
        openai_api_key=None,
        openai_model="gpt-test",
        openai_max_history_messages=4,
        openai_timeout_seconds=5.0,
    )
    defaults.update(overrides)
    settings = replace(base, **defaults)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    return settings


@pytest.fixture
def tmp_settings(tmp_path: Path) -> Settings:
    return _build_settings(tmp_path)


@pytest.fixture
def make_settings(tmp_path: Path):
    def _factory(**overrides) -> Settings:
        return _build_settings(tmp_path, **overrides)

    return _factory
