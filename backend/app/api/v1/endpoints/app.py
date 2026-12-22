"""Public app release info and APK download for in-app updates."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.core.errors import NotFoundError

router = APIRouter(tags=["App"])

RELEASE_FILE = "app_release.json"
APK_DIR = "releases"
APK_NAME = "krikora-latest.apk"
DOWNLOAD_PATH = "/api/v1/app/download"


def _release_path() -> Path:
    return get_settings().data_dir / RELEASE_FILE


def _apk_path() -> Path:
    return get_settings().data_dir / APK_DIR / APK_NAME


@router.get("/app/release")
def app_release() -> dict[str, Any]:
    """Latest published Android app release. The app compares version_code with its own."""
    path = _release_path()
    if not path.is_file():
        raise NotFoundError("app release", "latest")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise NotFoundError("app release", "latest")
    if not isinstance(data, dict):
        raise NotFoundError("app release", "latest")
    apk = _apk_path()
    data["download_available"] = apk.is_file()
    if apk.is_file():
        data["download_path"] = DOWNLOAD_PATH
    else:
        data.setdefault("download_path", "")
    return data


@router.get("/app/download")
def app_download() -> FileResponse:
    """Latest APK package. Only served when the file is present on the server."""
    apk = _apk_path()
    if not apk.is_file():
        raise NotFoundError("app package", "latest")
    return FileResponse(
        path=str(apk),
        media_type="application/vnd.android.package-archive",
        filename=APK_NAME,
    )
