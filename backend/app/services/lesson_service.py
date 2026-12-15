"""课包导入、版本保护、六大能力模块学习路径与按题累加进度服务。

核心约束：
1. 课包与题目具备稳定 ID、version、module（音标/词汇/语法/阅读/听力/口语）与 unit_order。
2. 同版本同内容幂等重跑；已有学习记录的课包若内容变化但未升版本，禁止静默覆盖。
3. 完成记录按 (profile_id, lesson_id, item_id) 原子累加，禁止整课覆盖。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from app.db.database import Database
from app.services.profile_service import utc_now_iso

LEARNING_MODULES: tuple[dict[str, str], ...] = (
    {
        "id": "phonetics",
        "name": "音标与拼读",
        "en_name": "Phonetics & Phonics",
        "goal": "掌握发音规则与音素拆解，做到见词能读、听音能写",
    },
    {
        "id": "vocabulary",
        "name": "词汇与拼写",
        "en_name": "Vocabulary",
        "goal": "按学段词书分单元积累高频词，可选自动加入复习队列",
    },
    {
        "id": "grammar",
        "name": "系统语法",
        "en_name": "Grammar",
        "goal": "建立句型与语法骨架，通过例句对比与即时小测巩固",
    },
    {
        "id": "reading",
        "name": "阅读理解",
        "en_name": "Reading Comprehension",
        "goal": "通过分级故事与四六级/雅思托福篇章精读，训练限时定位与出题证据句拆解",
    },
    {
        "id": "listening",
        "name": "听力训练",
        "en_name": "Listening",
        "goal": "通过单句重播、变速精听与听写训练抓取关键信息",
    },
    {
        "id": "speaking",
        "name": "口语交际",
        "en_name": "Speaking",
        "goal": "通过高频场景句型跟读、造句与录音回听实现开口输出",
    },
)

VALID_MODULE_IDS = {m["id"] for m in LEARNING_MODULES}


class LessonConflictError(ValueError):
    """课包存在学习记录且同版本内容被篡改时抛出的保护异常。"""


def compute_payload_hash(payload: dict[str, Any]) -> str:
    """计算规范化 JSON 的 SHA256 内容哈希。"""
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class LessonService:
    """课包管理、学习路径与进度领域服务。"""

    def __init__(self, db: Database, packs_dir: Path) -> None:
        self.db = db
        self.packs_dir = packs_dir

    def import_all_packs(self) -> list[dict[str, Any]]:
        """扫描课包目录并增量导入（未变更文件按 mtime_ns + size 毫秒级跳过磁盘读取与 JSON 解析）。"""
        if not self.packs_dir.exists():
            return []
        with self.db.transaction() as conn:
            cached_rows = conn.execute(
                "SELECT id, version, pack_dir, file_mtime_ns, file_size FROM lessons"
            ).fetchall()
        fast_cache = {
            str(r["pack_dir"]): (
                str(r["id"]),
                str(r["version"]),
                int(r["file_mtime_ns"] or 0),
                int(r["file_size"] or 0),
            )
            for r in cached_rows
        }

        results: list[dict[str, Any]] = []
        for pack_file in sorted(self.packs_dir.glob("*/lesson.json")):
            st = pack_file.stat()
            cached = fast_cache.get(pack_file.parent.name)
            if (
                cached
                and cached[2] > 0
                and cached[2] == st.st_mtime_ns
                and cached[3] == st.st_size
            ):
                results.append({"id": cached[0], "version": cached[1], "status": "unchanged"})
                continue
            results.append(self.import_pack_file(pack_file))
        return results

    def import_pack_file(self, pack_file: Path) -> dict[str, Any]:
        """导入单个 lesson.json 课包文件并执行版本保护校验。"""
        st = pack_file.stat()
        payload = json.loads(pack_file.read_text(encoding="utf-8"))
        lesson_id = str(payload["id"]).strip()
        version = str(payload["version"]).strip()
        title = str(payload["title"]).strip()
        subtitle = str(payload.get("subtitle", "")).strip()
        book = str(payload.get("book", "")).strip()
        stage = str(payload["stage"]).strip()
        module = str(payload.get("module", "listening")).strip()
        if module not in VALID_MODULE_IDS:
            module = "listening"
        unit_order = int(payload.get("unit_order", 1))
        item_count = len(payload.get("items", []))
        content_hash = compute_payload_hash(payload)
        pack_dir_name = pack_file.parent.name
        now = utc_now_iso()

        with self.db.transaction() as conn:
            existing = conn.execute(
                "SELECT version, content_hash, item_count FROM lessons WHERE id = ?",
                (lesson_id,),
            ).fetchone()

            if existing:
                if (
                    existing["version"] == version
                    and existing["content_hash"] == content_hash
                    and int(existing["item_count"]) == item_count
                ):
                    conn.execute(
                        "UPDATE lessons SET file_mtime_ns = ?, file_size = ? WHERE id = ?",
                        (st.st_mtime_ns, st.st_size, lesson_id),
                    )
                    return {"id": lesson_id, "version": version, "status": "unchanged"}

                has_progress = conn.execute(
                    "SELECT 1 FROM lesson_item_completions WHERE lesson_id = ? LIMIT 1",
                    (lesson_id,),
                ).fetchone()
                if (
                    existing["version"] == version
                    and existing["content_hash"] != content_hash
                    and has_progress
                ):
                    raise LessonConflictError(
                        f"Lesson '{lesson_id}' v{version} already has learning records; "
                        "bump version or use a new item/lesson id instead of overwriting."
                    )

                conn.execute(
                    """
                    UPDATE lessons
                    SET version = ?, content_hash = ?, title = ?, subtitle = ?, book = ?,
                        stage = ?, module = ?, unit_order = ?, item_count = ?,
                        file_mtime_ns = ?, file_size = ?,
                        pack_dir = ?, payload_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        version,
                        content_hash,
                        title,
                        subtitle,
                        book,
                        stage,
                        module,
                        unit_order,
                        item_count,
                        st.st_mtime_ns,
                        st.st_size,
                        pack_dir_name,
                        json.dumps(payload, ensure_ascii=False),
                        now,
                        lesson_id,
                    ),
                )
                return {"id": lesson_id, "version": version, "status": "updated"}

            conn.execute(
                """
                INSERT INTO lessons
                    (id, version, content_hash, title, subtitle, book, stage, module,
                     unit_order, item_count, file_mtime_ns, file_size, pack_dir, payload_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lesson_id,
                    version,
                    content_hash,
                    title,
                    subtitle,
                    book,
                    stage,
                    module,
                    unit_order,
                    item_count,
                    st.st_mtime_ns,
                    st.st_size,
                    pack_dir_name,
                    json.dumps(payload, ensure_ascii=False),
                    now,
                ),
            )
            return {"id": lesson_id, "version": version, "status": "imported"}

    def list_lessons(
        self,
        profile_id: str,
        allowed_stages: list[str] | None = None,
        module: str | None = None,
        include_item_ids: bool = True,
    ) -> list[dict[str, Any]]:
        """查询当前档案允许访问学段（及指定能力模块）内的课包元数据及完成统计。"""
        with self.db.transaction() as conn:
            rows = conn.execute(
                """
                SELECT id, version, title, subtitle, book, stage, module, unit_order, item_count
                FROM lessons
                WHERE id NOT IN (SELECT lesson_id FROM textbook_state WHERE profile_id=? AND trashed=1)
                ORDER BY unit_order ASC, stage ASC, id ASC
                """, (profile_id,),
            ).fetchall()
            completed_rows = conn.execute(
                "SELECT lesson_id, item_id FROM lesson_item_completions WHERE profile_id = ?",
                (profile_id,),
            ).fetchall()

        stage_set = set(allowed_stages) if allowed_stages is not None else None
        done_map: dict[str, set[str]] = {}
        for row in completed_rows:
            done_map.setdefault(row["lesson_id"], set()).add(row["item_id"])

        items: list[dict[str, Any]] = []
        for row in rows:
            if stage_set is not None and row["stage"] not in stage_set:
                continue
            if module and row["module"] != module:
                continue
            total_items = int(row["item_count"])
            done_ids = done_map.get(row["id"], set())
            completed_count = len(done_ids)
            percent = int(round((completed_count / total_items) * 100)) if total_items else 0
            entry: dict[str, Any] = {
                "id": row["id"],
                "version": row["version"],
                "title": row["title"],
                "subtitle": row["subtitle"].replace("自动入复习队列", "可选自动加入复习"),
                "book": row["book"],
                "stage": row["stage"],
                "module": row["module"],
                "unit_order": int(row["unit_order"]),
                "total_items": total_items,
                "completed_count": completed_count,
                "percent": percent,
            }
            if include_item_ids:
                entry["completed_item_ids"] = sorted(done_ids)
            items.append(entry)
        return items

    def get_learning_path(
        self, profile_id: str, allowed_stages: list[str]
    ) -> dict[str, Any]:
        """按科学顺序（音标→词汇→语法→阅读→听力→口语）汇总当前档案的系统学习路径与推荐下一步。"""
        lessons = self.list_lessons(
            profile_id, allowed_stages=allowed_stages, include_item_ids=False
        )
        # 用北京时间的零点转换为 UTC 范围，让时间索引仍然有效。
        local = datetime.now(timezone(timedelta(hours=8)))
        start = local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
        with self.db.transaction() as conn:
            rows = conn.execute("""
                SELECT l.module, l.stage, count(DISTINCT e.lesson_id || char(0) || e.item_id) AS n,
                       SUM(e.elapsed_ms) AS elapsed
                FROM learning_events e JOIN lessons l ON e.lesson_id=l.id
                WHERE e.profile_id=? AND e.completed_at>=? AND e.completed_at<?
                  AND NOT (l.module='grammar' AND json_extract(e.answer_json, '$.correct') IS 0)
                GROUP BY l.module, l.stage
            """, (profile_id, start.isoformat(), (start + timedelta(days=1)).isoformat())).fetchall()
            due = conn.execute("SELECT count(*) FROM vocab_items WHERE profile_id=? AND next_review_at<=?",
                               (profile_id, utc_now_iso())).fetchone()[0]
        today = [dict(r) for r in rows if r["stage"] in allowed_stages]
        by_module: dict[str, list[dict[str, Any]]] = {m["id"]: [] for m in LEARNING_MODULES}
        for lesson in lessons:
            by_module.setdefault(lesson["module"], []).append(lesson)

        modules_out: list[dict[str, Any]] = []
        recommended_next: dict[str, Any] | None = None
        total_items_all = 0
        done_items_all = 0

        for idx, meta in enumerate(LEARNING_MODULES, start=1):
            mod_lessons = by_module.get(meta["id"], [])
            mod_total = sum(l["total_items"] for l in mod_lessons)
            mod_done = sum(l["completed_count"] for l in mod_lessons)
            total_items_all += mod_total
            done_items_all += mod_done
            mod_percent = int(round((mod_done / mod_total) * 100)) if mod_total else 0

            if recommended_next is None:
                for l in mod_lessons:
                    if l["percent"] < 100:
                        recommended_next = l
                        break

            modules_out.append(
                {
                    "order": idx,
                    "id": meta["id"],
                    "name": meta["name"],
                    "en_name": meta["en_name"],
                    "goal": meta["goal"],
                    "lesson_count": len(mod_lessons),
                    "completed_items": mod_done,
                    "total_items": mod_total,
                    "percent": mod_percent,
                    "lessons": mod_lessons,
                }
            )

        overall_percent = (
            int(round((done_items_all / total_items_all) * 100)) if total_items_all else 0
        )
        return {
            "profile_id": profile_id,
            "allowed_stages": allowed_stages,
            "overall_percent": overall_percent,
            "today": today,
            "date": local.date().isoformat(),
            "due_count": due,
            "completed_items": done_items_all,
            "total_items": total_items_all,
            "recommended_next": recommended_next,
            "modules": modules_out,
        }

    def assert_lesson_access(self, lesson_id: str, allowed_stages: list[str]) -> None:
        """校验目标课包是否在允许学段内；不存在抛 KeyError，越权抛 PermissionError。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT stage FROM lessons WHERE id = ?",
                (lesson_id,),
            ).fetchone()
        if not row:
            raise KeyError(f"Lesson '{lesson_id}' not found.")
        if row["stage"] not in set(allowed_stages):
            raise PermissionError(
                f"Lesson '{lesson_id}' (stage '{row['stage']}') is not allowed for this profile."
            )

    def get_lesson_detail(
        self, lesson_id: str, profile_id: str, allowed_stages: list[str] | None = None
    ) -> dict[str, Any] | None:
        """获取课包完整内容与指定档案的逐题完成记录（含学段权限校验）。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id, version, stage, pack_dir, payload_json FROM lessons WHERE id = ?",
                (lesson_id,),
            ).fetchone()
            if not row:
                return None
            if allowed_stages is not None and row["stage"] not in set(allowed_stages):
                raise PermissionError(
                    f"Lesson '{lesson_id}' (stage '{row['stage']}') is not allowed for this profile."
                )
            done_rows = conn.execute(
                """
                SELECT item_id, answer_json, completed_at
                FROM lesson_item_completions
                WHERE profile_id = ? AND lesson_id = ?
                """,
                (profile_id, lesson_id),
            ).fetchall()

        payload = json.loads(row["payload_json"])
        completions = {
            r["item_id"]: {
                "answer": json.loads(r["answer_json"]),
                "completed_at": r["completed_at"],
            }
            for r in done_rows
        }
        return {
            "lesson": payload,
            "pack_dir": row["pack_dir"],
            "completions": completions,
        }

    def complete_item(
        self,
        profile_id: str,
        lesson_id: str,
        item_id: str,
        answer: dict[str, Any],
        allowed_stages: list[str] | None = None,
        event_key: str | None = None,
        elapsed_ms: int = 0,
    ) -> dict[str, Any]:
        """原子记录单题完成状态（含学段权限校验，按题累加绝不覆盖）。"""
        now = utc_now_iso()
        with self.db.transaction() as conn:
            lesson_row = conn.execute(
                "SELECT version, stage, payload_json FROM lessons WHERE id = ?",
                (lesson_id,),
            ).fetchone()
            if not lesson_row:
                raise KeyError(f"Lesson '{lesson_id}' not found.")
            if allowed_stages is not None and lesson_row["stage"] not in set(allowed_stages):
                raise PermissionError(
                    f"Lesson '{lesson_id}' (stage '{lesson_row['stage']}') is not allowed for this profile."
                )

            payload = json.loads(lesson_row["payload_json"])
            item = next((i for i in payload.get("items", []) if i["id"] == item_id), None)
            if item is None:
                raise KeyError(f"Item '{item_id}' not found in lesson '{lesson_id}'.")

            # 语法尝试全部入历史，只有答对才计作完成。阅读按题目定义复算得分。
            if item["type"] == "grammar_lesson" and "selected" in answer:
                answer = {**answer, "correct": answer["selected"] == item.get("correct_option")}
            if item["type"] == "reading_comprehension" and isinstance(answer.get("answers"), dict):
                questions = item.get("rc_questions", [])
                wrong = [q["id"] for q in questions if answer["answers"].get(q["id"]) != q["correct_option"]]
                answer = {**answer, "wrong": wrong, "total": len(questions), "score": len(questions) - len(wrong)}
            completed = not (item["type"] == "grammar_lesson" and answer.get("correct") is False)
            event = conn.execute(
                """
                INSERT INTO learning_events
                    (profile_id, lesson_id, lesson_version, item_id, answer_json, completed_at, event_key, elapsed_ms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id, event_key) DO NOTHING
                """,
                (profile_id, lesson_id, lesson_row["version"], item_id, json.dumps(answer, ensure_ascii=False),
                 now, event_key, elapsed_ms),
            )
            if not event.rowcount:
                original = conn.execute(
                    "SELECT * FROM learning_events WHERE profile_id=? AND event_key=?", (profile_id, event_key)
                ).fetchone()
                if original["lesson_id"] != lesson_id or original["item_id"] != item_id:
                    raise ValueError("作答编号已用于其他题目")
                now = original["completed_at"]
                answer = json.loads(original["answer_json"])
                completed = not (item["type"] == "grammar_lesson" and answer.get("correct") is False)
            elif completed:
                conn.execute(
                    """
                    INSERT INTO lesson_item_completions
                        (profile_id, lesson_id, lesson_version, item_id, answer_json, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(profile_id, lesson_id, item_id) DO UPDATE SET
                        lesson_version = excluded.lesson_version,
                        answer_json = excluded.answer_json,
                        completed_at = excluded.completed_at
                    """,
                    (
                        profile_id,
                        lesson_id,
                        lesson_row["version"],
                        item_id,
                        json.dumps(answer, ensure_ascii=False),
                        now,
                    ),
                )
            done_count = conn.execute(
                "SELECT COUNT(*) FROM lesson_item_completions WHERE profile_id = ? AND lesson_id = ?",
                (profile_id, lesson_id),
            ).fetchone()[0]

        total_items = len(payload.get("items", []))
        return {
            "profile_id": profile_id,
            "lesson_id": lesson_id,
            "item_id": item_id,
            "completed": completed,
            "answer": answer,
            "completed_count": done_count,
            "total_items": total_items,
            "percent": int(round((done_count / total_items) * 100)) if total_items else 0,
            "completed_at": now,
        }
