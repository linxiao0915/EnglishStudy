"""学习档案管理、学段分级权限与家长锁 PIN 码服务。

提供多档案查询、创建、学段权限解析与更新，以及基于 SHA256 加盐的档案 PIN 码保护，
防止低学段儿童误切换进入高学段成人备考档案。
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from app.db.database import Database

VALID_STAGES = ("kids", "primary", "junior", "senior", "cet4", "cet6", "ielts", "toefl")


def utc_now_iso() -> str:
    """返回当前 UTC 时间的 ISO-8601 字符串。"""
    return datetime.now(timezone.utc).isoformat()


def hash_profile_pin(profile_id: str, pin: str) -> str:
    """使用 profile_id 作为盐值计算 PIN 码 SHA256 哈希。"""
    return hashlib.sha256(f"es-pin::{profile_id}::{pin}".encode("utf-8")).hexdigest()


def parse_allowed_stages(raw_value: str, fallback_stage: str) -> list[str]:
    """解析数据库中的 allowed_stages 字段，未配置时默认仅允许自身学段。"""
    if raw_value:
        try:
            parsed = json.loads(raw_value)
            if isinstance(parsed, list):
                cleaned = [s for s in parsed if s in VALID_STAGES]
                if cleaned:
                    return list(dict.fromkeys(cleaned))
        except json.JSONDecodeError:
            pass
    return [fallback_stage] if fallback_stage in VALID_STAGES else []


def _row_to_profile(row: Any) -> dict[str, Any]:
    """将 SQLite 行记录转换为公开档案字典（绝不泄露 pin_hash）。"""
    data = dict(row)
    pin_hash = str(data.pop("pin_hash", "") or "")
    data["has_pin"] = bool(pin_hash)
    data["allowed_stages"] = parse_allowed_stages(
        str(data.get("allowed_stages", "")), str(data["stage"])
    )
    return data


class ProfileService:
    """学习档案领域服务。"""

    def __init__(self, db: Database) -> None:
        self.db = db

    def ensure_default_profiles(self) -> None:
        """若数据库尚无档案，初始化小学系统学习与四六级/雅思托福两个默认档案。"""
        with self.db.transaction() as conn:
            count = conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
            if count > 0:
                return
            now = utc_now_iso()
            defaults = [
                ("kids-demo", "小学英语（系统学习）", "primary", json.dumps(["kids", "primary"]), "", now),
                (
                    "cet4-demo",
                    "四六级 / 雅思托福 & 口语",
                    "cet4",
                    json.dumps(["cet4", "cet6", "ielts", "toefl"]),
                    "",
                    now,
                ),
            ]
            conn.executemany(
                "INSERT INTO profiles (id, name, stage, allowed_stages, pin_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                defaults,
            )

    def list_profiles(self) -> list[dict[str, Any]]:
        """列出所有学习档案及其允许访问的学段。"""
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT id, name, stage, allowed_stages, pin_hash, created_at FROM profiles ORDER BY created_at ASC"
            ).fetchall()
            return [_row_to_profile(row) for row in rows]

    def get_profile(self, profile_id: str) -> dict[str, Any] | None:
        """按 ID 查询单个学习档案。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, name, stage, allowed_stages, pin_hash, created_at FROM profiles WHERE id = ?",
                (profile_id,),
            ).fetchone()
            return _row_to_profile(row) if row else None

    def create_profile(
        self,
        profile_id: str,
        name: str,
        stage: str,
        allowed_stages: list[str] | None = None,
    ) -> dict[str, Any]:
        """创建新学习档案；未指定 allowed_stages 时默认仅开放自身学段。"""
        stages = list(dict.fromkeys(allowed_stages)) if allowed_stages else [stage]
        now = utc_now_iso()
        with self.db.transaction() as conn:
            exists = conn.execute(
                "SELECT 1 FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
            if exists:
                raise ValueError(f"Profile '{profile_id}' already exists.")
            conn.execute(
                """
                INSERT INTO profiles (id, name, stage, allowed_stages, pin_hash, created_at)
                VALUES (?, ?, ?, ?, '', ?)
                """,
                (profile_id, name, stage, json.dumps(stages), now),
            )
            return {
                "id": profile_id,
                "name": name,
                "stage": stage,
                "allowed_stages": stages,
                "has_pin": False,
                "created_at": now,
            }

    def update_allowed_stages(self, profile_id: str, allowed_stages: list[str]) -> dict[str, Any]:
        """更新指定档案允许访问的学段列表。"""
        cleaned = list(dict.fromkeys(s for s in allowed_stages if s in VALID_STAGES))
        if not cleaned:
            raise ValueError("allowed_stages cannot be empty.")
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, name, stage, pin_hash, created_at FROM profiles WHERE id = ?",
                (profile_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Profile '{profile_id}' not found.")
            conn.execute(
                "UPDATE profiles SET allowed_stages = ? WHERE id = ?",
                (json.dumps(cleaned), profile_id),
            )
            return {
                "id": row["id"],
                "name": row["name"],
                "stage": row["stage"],
                "allowed_stages": cleaned,
                "has_pin": bool(row["pin_hash"]),
                "created_at": row["created_at"],
            }

    def verify_pin(self, profile_id: str, pin: str) -> bool:
        """校验档案 PIN 码；未设置 PIN 码的档案默认放行。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT pin_hash FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
        if not row:
            raise KeyError(f"Profile '{profile_id}' not found.")
        stored = str(row["pin_hash"] or "")
        if not stored:
            return True
        return hmac.compare_digest(stored, hash_profile_pin(profile_id, pin))

    def set_pin(self, profile_id: str, current_pin: str, new_pin: str) -> dict[str, Any]:
        """设置、修改或清除档案家长锁 PIN 码。"""
        cleaned_new = new_pin.strip()
        if cleaned_new and len(cleaned_new) < 4:
            raise ValueError("PIN must be at least 4 characters.")

        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, name, stage, allowed_stages, pin_hash, created_at FROM profiles WHERE id = ?",
                (profile_id,),
            ).fetchone()
            if not row:
                raise KeyError(f"Profile '{profile_id}' not found.")
            stored = str(row["pin_hash"] or "")
            if stored and not hmac.compare_digest(stored, hash_profile_pin(profile_id, current_pin)):
                raise PermissionError("Current PIN is incorrect.")

            next_hash = hash_profile_pin(profile_id, cleaned_new) if cleaned_new else ""
            conn.execute(
                "UPDATE profiles SET pin_hash = ? WHERE id = ?",
                (next_hash, profile_id),
            )
            updated = dict(row)
            updated["pin_hash"] = next_hash
            return _row_to_profile(updated)
