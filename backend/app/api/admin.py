"""系统运维、离线音频缓存治理与网页家长端轻量/全量备份子路由模块。"""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Callable

from fastapi import APIRouter, Depends, Response

from app.config import AppSettings
from app.db.backup import create_full_backup
from app.services.tts_cache_service import TTSCacheService


def build_admin_router(
    settings: AppSettings,
    tts_cache: TTSCacheService,
    require_family_auth: Callable[..., None],
) -> APIRouter:
    """构建 /api/admin 子路由，提供 SQLite 一致性备份与语音缓存管理。"""
    router = APIRouter(prefix="/admin", tags=["admin"])

    @router.get("/backup", dependencies=[Depends(require_family_auth)])
    def download_backup(mode: str = "full") -> Response:
        """网页家长端一键下载备份包：mode=light 仅含个人数据(库+录音+自制教材)；mode=full 含全量课包。"""
        light = (mode or "").strip().lower() == "light"
        with tempfile.TemporaryDirectory(prefix="es_webbackup_") as tmp:
            tmp_dir = Path(tmp)
            snap = tmp_dir / "db" / "english_study.db"
            snap.parent.mkdir(parents=True, exist_ok=True)
            src = sqlite3.connect(str(settings.db_path))
            try:
                dst = sqlite3.connect(str(snap))
                with dst:
                    src.backup(dst)
                dst.close()
            finally:
                src.close()
            fname = "english_study_personal_backup.zip" if light else "english_study_backup.zip"
            out_zip = tmp_dir / fname
            create_full_backup(
                snap,
                settings.recordings_dir,
                settings.packs_dir,
                out_zip,
                only_custom_packs=light,
            )
            data = out_zip.read_bytes()
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{fname}"'},
        )

    @router.get("/cache-stats", dependencies=[Depends(require_family_auth)])
    def get_cache_stats() -> dict[str, Any]:
        """查询本地离线语音缓存文件数与占用空间。"""
        return tts_cache.get_cache_stats()

    @router.post("/cache-clear", dependencies=[Depends(require_family_auth)])
    def clear_cache() -> dict[str, int]:
        """一键清空可再生本地语音缓存，释放磁盘空间。"""
        return tts_cache.clear_cache()

    return router
