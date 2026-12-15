"""全局生词本与 Anki FSRS 间隔重复调度服务。

核心约束：
1. 生词按 (profile_id, normalized_word) 严格去重，不重复建词卡。
2. 同一词在不同课文有不同语境/释义时，保留多条 vocab_sources 来源句，不覆盖旧释义。
3. 复习采用开源 FSRS（Free Spaced Repetition Scheduler）四档评分（again / hard / good / easy），
   同时向下兼容旧两档（forgot -> again, remembered -> good），基于 submission_id 保证跨设备幂等。
4. 持久化 FSRS Card 状态到 vocab_items.fsrs_state_json，并在 review_logs 记录 algorithm_version = fsrs-v2。
"""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from sqlite3 import Connection
from typing import Any

from fsrs import Card, Rating, Scheduler

from app.db.database import Database

ALGORITHM_VERSION = "fsrs-v2"
RATING_MAP: dict[str, Rating] = {
    "again": Rating.Again,
    "forgot": Rating.Again,
    "hard": Rating.Hard,
    "good": Rating.Good,
    "remembered": Rating.Good,
    "easy": Rating.Easy,
}


def normalize_word(word: str) -> str:
    """规范化英文词条用于去重匹配。"""
    return " ".join(word.strip().lower().split())


def resolve_fsrs_rating(rating: str) -> Rating:
    """将请求评分字符串映射为 FSRS Rating 枚举。"""
    mapped = RATING_MAP.get(rating.strip().lower())
    if mapped is None:
        raise ValueError(f"Unsupported review rating: {rating}")
    return mapped


def load_fsrs_card(fsrs_state_json: str) -> Card:
    """从持久化 JSON 恢复 FSRS Card，空值或损坏时初始化新卡片。"""
    if not fsrs_state_json:
        return Card()
    try:
        return Card.from_json(fsrs_state_json)
    except Exception:
        return Card()


class VocabService:
    """生词本与 FSRS 复习队列领域服务。"""

    def __init__(self, db: Database) -> None:
        self.db = db
        self._scheduler_cache: dict[float, Scheduler] = {}

    def _scheduler_for(self, desired_retention: float) -> Scheduler:
        """按目标保留率创建/复用 FSRS 调度器（关闭随机偏移，保证预览与调度一致）。"""
        key = round(float(desired_retention), 3)
        sched = self._scheduler_cache.get(key)
        if sched is None:
            sched = Scheduler(
                learning_steps=(timedelta(minutes=1), timedelta(minutes=10)),
                relearning_steps=(timedelta(minutes=10),),
                enable_fuzzing=False,
                desired_retention=key,
            )
            self._scheduler_cache[key] = sched
        return sched

    def collect_word(
        self,
        profile_id: str,
        word: str,
        phonetic: str,
        meaning: str,
        lesson_id: str,
        item_id: str,
        source_sentence: str,
        *, connection: Connection | None = None,
    ) -> dict[str, Any]:
        """收藏生词：同一档案去重，不同课文语境保留各自来源句。"""
        norm = normalize_word(word)
        if not norm:
            raise ValueError("Word cannot be empty.")

        now_iso = datetime.now(timezone.utc).isoformat()
        with (nullcontext(connection) if connection else self.db.transaction()) as conn:
            row = conn.execute(
                "SELECT id, phonetic FROM vocab_items WHERE profile_id = ? AND normalized_word = ?",
                (profile_id, norm),
            ).fetchone()

            if row:
                vocab_id = int(row["id"])
                created_new = False
                if not row["phonetic"] and phonetic:
                    conn.execute(
                        "UPDATE vocab_items SET phonetic = ? WHERE id = ?",
                        (phonetic, vocab_id),
                    )
            else:
                cursor = conn.execute(
                    """
                    INSERT INTO vocab_items
                        (profile_id, word, normalized_word, phonetic, interval_days, step_index, next_review_at, created_at)
                    VALUES (?, ?, ?, ?, 0, 0, ?, ?)
                    """,
                    (profile_id, word.strip(), norm, phonetic.strip(), now_iso, now_iso),
                )
                vocab_id = int(cursor.lastrowid)
                created_new = True

            conn.execute(
                """
                INSERT INTO vocab_sources (vocab_id, lesson_id, item_id, meaning, source_sentence, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(vocab_id, lesson_id, item_id) DO NOTHING
                """,
                (vocab_id, lesson_id, item_id, meaning.strip(), source_sentence.strip(), now_iso),
            )
            if connection is not None:
                return {"created": created_new, "card": {"id": vocab_id}}

        card = self.get_vocab_card(vocab_id, profile_id)
        return {"created": created_new, "card": card}

    def get_vocab_card(self, vocab_id: int, profile_id: str) -> dict[str, Any] | None:
        """查询单张词卡及其全部来源句。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM vocab_items WHERE id = ? AND profile_id = ?",
                (vocab_id, profile_id),
            ).fetchone()
            if not row:
                return None
            sources = conn.execute(
                """
                SELECT lesson_id, item_id, meaning, source_sentence, created_at
                FROM vocab_sources
                WHERE vocab_id = ?
                ORDER BY created_at ASC
                """,
                (vocab_id,),
            ).fetchall()
            card = dict(row)
            card["sources"] = [dict(s) for s in sources]
            return card

    def get_familiarity_sets(self, profile_id: str) -> dict[str, list[str]]:
        """返回当前档案的熟词 / 在学 / 已掌握词集合（供阅读点词熟悉度染色）。

        - known：手动「标为熟词」的词（最高优先级，阅读中置灰不再提示）。
        - learning：FSRS 生词本中仍在学习阶段的词（interval < 21 天）。
        - mastered：FSRS 生词本中已达到长期记忆的词（interval >= 21 天）。
        """
        with self.db.transaction() as conn:
            known = [
                r["normalized_word"]
                for r in conn.execute(
                    "SELECT normalized_word FROM known_words WHERE profile_id = ?", (profile_id,)
                ).fetchall()
            ]
            rows = conn.execute(
                "SELECT normalized_word, interval_days FROM vocab_items WHERE profile_id = ?",
                (profile_id,),
            ).fetchall()
        learning = [r["normalized_word"] for r in rows if int(r["interval_days"]) < 21]
        mastered = [r["normalized_word"] for r in rows if int(r["interval_days"]) >= 21]
        return {"known": known, "learning": learning, "mastered": mastered}

    def set_known_word(self, profile_id: str, word: str, known: bool) -> dict[str, Any]:
        """将单词标记为「熟词」（不再于阅读中高亮提示）或取消标记。"""
        norm = normalize_word(word)
        if not norm:
            raise ValueError("Word cannot be empty.")
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            if known:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO known_words (profile_id, normalized_word, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (profile_id, norm, now_iso),
                )
            else:
                conn.execute(
                    "DELETE FROM known_words WHERE profile_id = ? AND normalized_word = ?",
                    (profile_id, norm),
                )
        return {"word": norm, "known": known}

    def get_fsrs_prefs(self, profile_id: str) -> dict[str, Any]:
        """读取当前档案的 FSRS 目标保留率与每日复习上限。"""
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT desired_retention, daily_review_limit FROM profile_fsrs_prefs WHERE profile_id = ?",
                (profile_id,),
            ).fetchone()
        if not row:
            return {"desired_retention": 0.90, "daily_review_limit": 100}
        return {
            "desired_retention": float(row["desired_retention"]),
            "daily_review_limit": int(row["daily_review_limit"]),
        }

    def set_fsrs_prefs(
        self, profile_id: str, desired_retention: float, daily_review_limit: int
    ) -> dict[str, Any]:
        """设置 FSRS 目标保留率（0.70~0.97）与每日复习上限（1~1000）。"""
        if not 0.70 <= float(desired_retention) <= 0.97:
            raise ValueError("目标保留率需在 0.70 ~ 0.97 之间。")
        if not 1 <= int(daily_review_limit) <= 1000:
            raise ValueError("每日复习上限需在 1 ~ 1000 之间。")
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO profile_fsrs_prefs (profile_id, desired_retention, daily_review_limit, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(profile_id) DO UPDATE SET
                    desired_retention = excluded.desired_retention,
                    daily_review_limit = excluded.daily_review_limit,
                    updated_at = excluded.updated_at
                """,
                (profile_id, float(desired_retention), int(daily_review_limit), now_iso),
            )
        return {"desired_retention": float(desired_retention), "daily_review_limit": int(daily_review_limit)}

    def _preview(self, card: dict[str, Any], now: datetime, retention: float) -> dict[str, int]:
        """只预估队首卡的间隔，不更新学习状态或写入日志。"""
        state = load_fsrs_card(card["fsrs_state_json"])
        scheduler = self._scheduler_for(retention)
        seconds = {}
        for name in ("again", "hard", "good", "easy"):
            future, _ = scheduler.review_card(state, RATING_MAP[name], review_datetime=now)
            seconds[name] = int((future.due - now).total_seconds())
        return seconds

    def list_vocab(
        self, profile_id: str, due_only: bool = False, with_practice: bool = False
    ) -> list[dict[str, Any]]:
        """列出指定档案的全部生词或仅当前到期需复习的生词。"""
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        practice = {}
        retention = 0.90
        with self.db.transaction() as conn:
            prefs_row = conn.execute(
                "SELECT desired_retention, daily_review_limit FROM profile_fsrs_prefs WHERE profile_id = ?",
                (profile_id,),
            ).fetchone()
            retention = float(prefs_row["desired_retention"]) if prefs_row else 0.90
            daily_limit = int(prefs_row["daily_review_limit"]) if prefs_row else 100
            if due_only:
                rows = conn.execute(
                    """
                    SELECT * FROM vocab_items
                    WHERE profile_id = ? AND next_review_at <= ?
                      AND normalized_word NOT IN (
                          SELECT normalized_word FROM known_words WHERE profile_id = ?
                      )
                    ORDER BY next_review_at ASC, id ASC
                    LIMIT ?
                    """,
                    (profile_id, now_iso, profile_id, daily_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM vocab_items WHERE profile_id = ? ORDER BY created_at DESC, id DESC",
                    (profile_id,),
                ).fetchall()

            vocab_ids = [int(r["id"]) for r in rows]
            sources_map: dict[int, list[dict[str, Any]]] = {vid: [] for vid in vocab_ids}
            if vocab_ids:
                placeholders = ",".join("?" for _ in vocab_ids)
                src_rows = conn.execute(
                    f"""
                    SELECT vocab_id, lesson_id, item_id, meaning, source_sentence, created_at
                    FROM vocab_sources
                    WHERE vocab_id IN ({placeholders})
                    ORDER BY created_at ASC
                    """,
                    vocab_ids,
                ).fetchall()
                for s in src_rows:
                    sources_map[int(s["vocab_id"])].append(dict(s))

            if rows and with_practice:
                # 仅复习中心需要统计。今日按北京时间，困难词统计所有历史记录。
                midnight = now.astimezone(timezone(timedelta(hours=8))).replace(
                    hour=0, minute=0, second=0, microsecond=0,
                ).astimezone(timezone.utc).isoformat()
                counts = conn.execute(
                    """
                    WITH misses AS (
                        SELECT vocab_id, reviewed_at AS timestamp,
                               CASE WHEN rating = 'hard' THEN 0 ELSE 1 END AS missed
                        FROM review_logs
                        WHERE profile_id = ? AND rating IN ('again', 'forgot', 'hard')
                        UNION ALL
                        SELECT v.id, e.completed_at, 1
                        FROM learning_events AS e
                        JOIN vocab_items AS v ON v.profile_id = e.profile_id
                            AND v.normalized_word = lower(trim(json_extract(e.answer_json, '$.word')))
                        WHERE e.profile_id = ? AND json_valid(e.answer_json)
                            AND CAST(json_extract(e.answer_json, '$.mistakes') AS INTEGER) > 0
                    )
                    SELECT vocab_id, count(*) AS hard_count,
                           sum(CASE WHEN timestamp >= ? THEN missed ELSE 0 END) AS today_misses
                    FROM misses GROUP BY vocab_id
                    """,
                    (profile_id, profile_id, midnight),
                )
                practice = {r["vocab_id"]: (r["hard_count"], r["today_misses"]) for r in counts}

        result: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["sources"] = sources_map.get(int(row["id"]), [])
            if with_practice:
                item["hard_count"], item["today_misses"] = practice.get(item["id"], (0, 0))
            result.append(item)
        if due_only and result:
            result[0]["preview_seconds"] = self._preview(result[0], now, retention)
        return result

    def export_anki_tsv(self, profile_id: str) -> str:
        """导出当前档案全部生词为标准 Anki 兼容 TSV 文本（Tab 分隔）。"""
        cards = self.list_vocab(profile_id, due_only=False)
        lines = ["#separator:tab", "#html:false", "#columns:Word\tPhonetic\tMeaning\tContext"]
        for c in cards:
            word = str(c["word"]).replace("\t", " ").strip()
            phonetic = str(c["phonetic"] or "").replace("\t", " ").strip()
            meanings = "；".join(
                str(s["meaning"]).replace("\t", " ").replace("\n", " ") for s in c.get("sources", [])
            )
            sentences = " | ".join(
                str(s["source_sentence"]).replace("\t", " ").replace("\n", " ")
                for s in c.get("sources", [])
                if s.get("source_sentence")
            )
            lines.append(f"{word}\t{phonetic}\t{meanings}\t{sentences}")
        return "\n".join(lines) + "\n"

    def import_anki_tsv(self, profile_id: str, tsv_text: str) -> dict[str, int]:
        """从 TSV/CSV 文本批量导入生词（幂等合并到当前档案 FSRS 复习队列）。"""
        imported = 0
        merged = 0
        for raw_line in (tsv_text or "").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t") if "\t" in line else line.split(",")
            word = parts[0].strip() if len(parts) >= 1 else ""
            if not word or word.lower() == "word":
                continue
            if len(parts) >= 3:
                phonetic = parts[1].strip()
                meaning = parts[2].strip() or "（导入词卡）"
                sentence = parts[3].strip() if len(parts) >= 4 else ""
            elif len(parts) == 2:
                phonetic = ""
                meaning = parts[1].strip() or "（导入词卡）"
                sentence = ""
            else:
                phonetic = ""
                meaning = "（导入词卡）"
                sentence = ""
            res = self.collect_word(
                profile_id=profile_id,
                word=word,
                phonetic=phonetic,
                meaning=meaning[:280],
                lesson_id="anki-import",
                item_id=f"tsv-{normalize_word(word)[:40]}",
                source_sentence=sentence[:450],
            )
            if res["created"]:
                imported += 1
            else:
                merged += 1
        return {"imported": imported, "merged": merged}

    def submit_review(
        self,
        submission_id: str,
        profile_id: str,
        vocab_id: int,
        rating: str,
        *, connection: Connection | None = None,
    ) -> dict[str, Any]:
        """提交一次幂等复习：重复 submission_id 直接返回原结果，不重复写日志或推迟时间。"""
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        with (nullcontext(connection) if connection else self.db.transaction()) as conn:
            # 多设备同时重试时，在查重之前申请写锁。
            if not conn.in_transaction:
                conn.execute("BEGIN IMMEDIATE")
            existing_log = conn.execute(
                "SELECT * FROM review_logs WHERE submission_id = ?",
                (submission_id,),
            ).fetchone()
            if existing_log:
                if existing_log["profile_id"] != profile_id:
                    raise PermissionError("submission_id belongs to another profile.")
                vocab_row = conn.execute(
                    "SELECT * FROM vocab_items WHERE id = ? AND profile_id = ?",
                    (existing_log["vocab_id"], profile_id),
                ).fetchone()
                return {
                    "duplicate": True,
                    "log": dict(existing_log),
                    "vocab": dict(vocab_row) if vocab_row else None,
                }

            vocab = conn.execute(
                "SELECT * FROM vocab_items WHERE id = ? AND profile_id = ?",
                (vocab_id, profile_id),
            ).fetchone()
            if not vocab:
                raise KeyError(f"Vocab item {vocab_id} not found for profile '{profile_id}'.")

            prev_interval = int(vocab["interval_days"])
            fsrs_rating = resolve_fsrs_rating(rating)
            card = load_fsrs_card(str(vocab["fsrs_state_json"] or ""))
            prefs_row = conn.execute(
                "SELECT desired_retention FROM profile_fsrs_prefs WHERE profile_id = ?",
                (profile_id,),
            ).fetchone()
            retention = float(prefs_row["desired_retention"]) if prefs_row else 0.90
            next_card, _ = self._scheduler_for(retention).review_card(card, fsrs_rating, review_datetime=now)
            next_state_json = next_card.to_json()

            # 仅 FSRS 的 due 决定何时入队。分钟级步骤的整天间隔是 0。
            next_review_at = next_card.due.astimezone(timezone.utc).isoformat()
            next_interval = (next_card.due - now).days
            next_step = 0 if fsrs_rating == Rating.Again else int(vocab["step_index"]) + 1

            conn.execute(
                """
                UPDATE vocab_items
                SET step_index = ?, interval_days = ?, fsrs_state_json = ?, next_review_at = ?
                WHERE id = ? AND profile_id = ?
                """,
                (next_step, next_interval, next_state_json, next_review_at, vocab_id, profile_id),
            )
            cursor = conn.execute(
                """
                INSERT INTO review_logs
                    (submission_id, profile_id, vocab_id, rating, algorithm_version,
                     prev_interval_days, next_interval_days, reviewed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    submission_id,
                    profile_id,
                    vocab_id,
                    rating,
                    ALGORITHM_VERSION,
                    prev_interval,
                    next_interval,
                    now_iso,
                ),
            )
            log_row = conn.execute(
                "SELECT * FROM review_logs WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            updated_vocab = conn.execute(
                "SELECT * FROM vocab_items WHERE id = ?", (vocab_id,)
            ).fetchone()

        return {
            "duplicate": False,
            "log": dict(log_row),
            "vocab": dict(updated_vocab),
        }
