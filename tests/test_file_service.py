from __future__ import annotations

import re
from io import BytesIO

import numpy as np
import pytest
from fastapi import UploadFile

from app.services.file_service import (
    EmptyFileError,
    FileReadError,
    FileService,
    FileTooLargeError,
    UnsupportedFileError,
)


def _make_upload(filename: str, payload: bytes, content_type: str = "text/csv") -> UploadFile:
    return UploadFile(
        filename=filename,
        file=BytesIO(payload),
        headers={"content-type": content_type},
    )


async def test_save_upload_unsupported_extension_raises(tmp_settings):
    service = FileService(settings=tmp_settings)
    upload = _make_upload("notes.txt", b"hello", "text/plain")

    with pytest.raises(UnsupportedFileError):
        await service.save_upload(upload)

    stored = [p for p in tmp_settings.upload_dir.iterdir() if p.is_file()]
    assert stored == []


async def test_save_upload_too_large_cleans_destination(make_settings):
    tiny = make_settings(max_file_size="1KB", max_file_size_bytes=1024)
    service = FileService(settings=tiny)
    payload = b"a" * 4096
    upload = _make_upload("big.csv", payload)

    with pytest.raises(FileTooLargeError):
        await service.save_upload(upload)

    stored = [p for p in tiny.upload_dir.iterdir() if p.is_file()]
    assert stored == []


async def test_save_upload_empty_file_rejected(tmp_settings):
    service = FileService(settings=tmp_settings)
    upload = _make_upload("empty.csv", b"")

    with pytest.raises(EmptyFileError):
        await service.save_upload(upload)

    assert list(tmp_settings.upload_dir.iterdir()) == []


async def test_save_upload_roundtrip_and_safe_name(tmp_settings):
    service = FileService(settings=tmp_settings)
    csv_bytes = b"month,sales\n2025-01,100\n2025-02,150\n"
    upload = _make_upload("report attack;.csv", csv_bytes)

    stored = await service.save_upload(upload)

    assert re.match(r"^[0-9a-f]{32}_[A-Za-z0-9._-]+$", stored.saved_name)
    assert stored.kind == "table"
    assert stored.size_bytes == len(csv_bytes)
    assert stored.path.exists()

    reloaded = service.get_file(stored.file_id)
    assert reloaded.file_id == stored.file_id
    assert reloaded.saved_name == stored.saved_name

    dataframe = service.read_dataframe(reloaded)
    assert list(dataframe.columns) == ["month", "sales"]
    assert len(dataframe) == 2


async def test_read_dataframe_rejects_corrupted_json(tmp_settings):
    service = FileService(settings=tmp_settings)
    upload = _make_upload("data.json", b'[{"a": 1}, {"a": 2}]', "application/json")
    stored = await service.save_upload(upload)

    stored.path.write_text("not a json at all", encoding="utf-8")

    with pytest.raises(FileReadError):
        service.read_dataframe(stored)


def test_format_value_covers_special_types(tmp_settings):
    service = FileService(settings=tmp_settings)

    assert service.format_value(None) == "—"
    assert service.format_value(np.nan) == "—"
    assert service.format_value(1_234_567) == "1 234 567"
    assert service.format_value(3.14159).startswith("3.142")
    assert service.format_value("plain") == "plain"
