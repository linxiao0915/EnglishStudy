"""私密录音存储与权限控制服务。

录音文件按 profile_id 隔离存储在 data/recordings/，绝不挂到公开静态目录，
仅通过受控 API 按档案归属校验后流式读取或删除。
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from app.db.database import Database
from app.services.profile_service import utc_now_iso

ALLOWED_MIME_EXTENSIONS = {
    "audio/webm": ".webm",
    "audio/webm;codecs=opus": ".webm",
    "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/ogg": ".ogg",
    "audio/ogg;codecs=opus": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}


def pick_extension(mime_type: str) -> str:
    """根据浏览器上报的 MIME 类型选择安全的本地文件后缀。"""
    normalized = mime_type.split(";")[0].strip().lower()
    if mime_type.strip().lower() in ALLOWED_MIME_EXTENSIONS:
        return ALLOWED_MIME_EXTENSIONS[mime_type.strip().lower()]
    return ALLOWED_MIME_EXTENSIONS.get(normalized, ".bin")


class RecordingService:
    """用户跟读录音管理服务。"""

    def __init__(self, db: Database, recordings_dir: Path) -> None:
        self.db = db
        self.recordings_dir = recordings_dir
        self.recordings_dir.mkdir(parents=True, exist_ok=True)

    def save_recording(
        self,
        profile_id: str,
        lesson_id: str,
        item_id: str,
        mime_type: str,
        content: bytes,
        duration_ms: int = 0,
    ) -> dict[str, Any]:
        """保存一条跟读录音并写入数据库索引。"""
        if not content:
            raise ValueError("Recording audio content is empty.")

        rec_id = uuid.uuid4().hex
        ext = pick_extension(mime_type)
        rel_path = Path(profile_id) / f"{rec_id}{ext}"
        full_path = self.recordings_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(content)

        now = utc_now_iso()
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO recordings
                        (id, profile_id, lesson_id, item_id, file_path, mime_type, duration_ms, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        rec_id,
                        profile_id,
                        lesson_id,
                        item_id,
                        rel_path.as_posix(),
                        mime_type,
                        max(0, duration_ms),
                        now,
                    ),
                )
        except Exception:
            full_path.unlink(missing_ok=True)
            raise

        return {
            "id": rec_id,
            "profile_id": profile_id,
            "lesson_id": lesson_id,
            "item_id": item_id,
            "mime_type": mime_type,
            "duration_ms": max(0, duration_ms),
            "created_at": now,
        }

    def list_recordings(
        self, profile_id: str, lesson_id: str, item_id: str | None = None
    ) -> list[dict[str, Any]]:
        """列出指定档案在某课包（或某题）下的全部录音记录。"""
        with self.db.transaction() as conn:
            if item_id:
                rows = conn.execute(
                    """
                    SELECT id, profile_id, lesson_id, item_id, mime_type, duration_ms, created_at
                    FROM recordings
                    WHERE profile_id = ? AND lesson_id = ? AND item_id = ?
                    ORDER BY created_at DESC
                    """,
                    (profile_id, lesson_id, item_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, profile_id, lesson_id, item_id, mime_type, duration_ms, created_at
                    FROM recordings
                    WHERE profile_id = ? AND lesson_id = ?
                    ORDER BY created_at DESC
                    """,
                    (profile_id, lesson_id),
                ).fetchall()
        return [dict(r) for r in rows]

    def resolve_recording_file(self, rec_id: str, profile_id: str) -> tuple[Path, str]:
        """校验档案归属后返回录音本地路径与 MIME 类型。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT profile_id, file_path, mime_type FROM recordings WHERE id = ?",
                (rec_id,),
            ).fetchone()
        if not row:
            raise KeyError("Recording not found.")
        if row["profile_id"] != profile_id:
            raise PermissionError("Recording does not belong to current profile.")

        full_path = (self.recordings_dir / row["file_path"]).resolve()
        if self.recordings_dir.resolve() not in full_path.parents or not full_path.exists():
            raise FileNotFoundError("Recording file is missing on disk.")
        return full_path, str(row["mime_type"])

    def delete_recording(self, rec_id: str, profile_id: str) -> bool:
        """校验档案归属后删除录音记录与磁盘文件。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT profile_id, file_path FROM recordings WHERE id = ?",
                (rec_id,),
            ).fetchone()
            if not row:
                return False
            if row["profile_id"] != profile_id:
                raise PermissionError("Recording does not belong to current profile.")
            conn.execute("DELETE FROM recordings WHERE id = ?", (rec_id,))

        full_path = (self.recordings_dir / row["file_path"]).resolve()
        if self.recordings_dir.resolve() in full_path.parents:
            full_path.unlink(missing_ok=True)
        return True
