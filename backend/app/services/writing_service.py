"""写作草稿与历史版本 SQLite 持久化服务（对标 Anki / 本地优先工程实践）。

将作文草稿、历史版本从浏览器 localStorage 迁移至后端 SQLite，
纳入停写备份范围，实现跨电脑 / 平板共享作文版本。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.database import Database


class WritingService:
    """英语写作草稿与历史版本持久化领域服务。"""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get_draft(self, profile_id: str, prompt_id: str) -> dict[str, Any]:
        """读取指定档案在某作文题下的草稿。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT essay_text, updated_at FROM writing_drafts WHERE profile_id = ? AND prompt_id = ?",
                (profile_id, prompt_id),
            ).fetchone()
        if not row:
            return {"essay_text": "", "updated_at": ""}
        return {"essay_text": row["essay_text"], "updated_at": row["updated_at"]}

    def save_draft(self, profile_id: str, prompt_id: str, essay_text: str) -> dict[str, Any]:
        """自动保存当前草稿（按 profile + prompt 幂等覆盖，仅保留最新）。"""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO writing_drafts (profile_id, prompt_id, essay_text, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(profile_id, prompt_id)
                DO UPDATE SET essay_text = excluded.essay_text, updated_at = excluded.updated_at
                """,
                (profile_id, prompt_id, essay_text, now_iso),
            )
        return {"prompt_id": prompt_id, "updated_at": now_iso}

    def list_versions(self, profile_id: str, prompt_id: str) -> list[dict[str, Any]]:
        """按保存时间倒序列出某作文题的全部历史版本。"""
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT essay_text, word_count, issue_count, saved_at_ms
                FROM writing_versions
                WHERE profile_id = ? AND prompt_id = ?
                ORDER BY saved_at_ms DESC
                """,
                (profile_id, prompt_id),
            ).fetchall()
        return [
            {
                "text": r["essay_text"],
                "at": int(r["saved_at_ms"]),
                "word_count": int(r["word_count"]),
                "issue_count": int(r["issue_count"]),
            }
            for r in rows
        ]

    def save_version(
        self,
        profile_id: str,
        prompt_id: str,
        essay_text: str,
        word_count: int = 0,
        issue_count: int = 0,
        saved_at_ms: int | None = None,
    ) -> dict[str, Any]:
        """保存一个新历史版本（迁移旧浏览器版本时可携带原始时间戳）。"""
        now = datetime.now(timezone.utc)
        at_ms = int(saved_at_ms) if saved_at_ms else int(now.timestamp() * 1000)
        now_iso = now.isoformat()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO writing_versions
                    (profile_id, prompt_id, essay_text, word_count, issue_count, saved_at_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (profile_id, prompt_id, essay_text, int(word_count), int(issue_count), at_ms, now_iso),
            )
        return {"id": int(cur.lastrowid), "at": at_ms}
