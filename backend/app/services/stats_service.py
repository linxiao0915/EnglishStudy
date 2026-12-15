"""Anki 风格学习统计看板、90 天热力图、FSRS 记忆成熟度与顽固易错词本服务。"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from app.db.database import Database


def _activity_level(total: int) -> int:
    """将单日学习次数映射为 0..4 五档热力颜色等级。"""
    if total <= 0:
        return 0
    if total <= 3:
        return 1
    if total <= 10:
        return 2
    if total <= 25:
        return 3
    return 4


LOCAL_ZONE = timezone(timedelta(hours=8))


def local_day(timestamp: str) -> str:
    return datetime.fromisoformat(timestamp).astimezone(LOCAL_ZONE).date().isoformat()


class StatsService:
    """学习统计与顽固错词聚合服务。"""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get_overview(self, profile_id: str, days: int = 90, allowed_stages: list[str] | None = None) -> dict[str, Any]:
        """聚合指定档案的 90 天打卡热力图、连续天数、FSRS 成熟度与易错词。"""
        today = datetime.now(LOCAL_ZONE).date()
        comp_by_day: Counter[str] = Counter()
        rev_by_day: Counter[str] = Counter()
        typing_mistakes: Counter[str] = Counter()

        with self.db.transaction() as conn:
            comp_rows = conn.execute(
                "SELECT completed_at, answer_json, elapsed_ms FROM learning_events WHERE profile_id = ?",
                (profile_id,),
            ).fetchall()
            for r in comp_rows:
                day_key = local_day(r["completed_at"])
                comp_by_day[day_key] += 1
                try:
                    ans = json.loads(str(r["answer_json"] or "{}"))
                    word = str(ans.get("word") or "").strip()
                    mistakes = int(ans.get("mistakes") or 0)
                    if word and mistakes > 0:
                        typing_mistakes[word.lower()] += mistakes
                except Exception:
                    pass

            # 仅展示当前版本最后一次仍有错误的题目，重练通过后移出列表。
            retry_rows = conn.execute("""
                WITH latest AS (
                    SELECT lesson_id, item_id, MAX(id) AS id FROM learning_events
                    WHERE profile_id=? GROUP BY lesson_id, item_id
                )
                SELECT e.lesson_id, e.item_id, l.title, l.stage, l.module, e.completed_at
                FROM latest JOIN learning_events e ON e.id=latest.id
                JOIN lessons l ON l.id=e.lesson_id AND l.version=e.lesson_version
                WHERE (l.module='grammar' AND json_extract(e.answer_json, '$.correct') IS 0)
                   OR (l.module='reading' AND (
                       json_extract(e.answer_json, '$.score') < json_extract(e.answer_json, '$.total')
                       OR json_extract(e.answer_json, '$.right') < json_extract(e.answer_json, '$.total')
                   ))
                ORDER BY e.completed_at DESC
            """, (profile_id,)).fetchall()
            retries = [dict(row) for row in retry_rows
                       if allowed_stages is None or row["stage"] in allowed_stages]
            rev_rows = conn.execute(
                "SELECT vocab_id, rating, reviewed_at FROM review_logs WHERE profile_id = ?",
                (profile_id,),
            ).fetchall()
            lapse_by_vocab: Counter[int] = Counter()
            for r in rev_rows:
                day_key = local_day(r["reviewed_at"])
                rev_by_day[day_key] += 1
                rating = str(r["rating"]).lower()
                if rating in ("again", "forgot"):
                    lapse_by_vocab[int(r["vocab_id"])] += 2
                elif rating == "hard":
                    lapse_by_vocab[int(r["vocab_id"])] += 1

            vocab_rows = conn.execute(
                """
                SELECT v.id, v.word, v.normalized_word, v.phonetic, v.interval_days,
                       COALESCE((SELECT meaning FROM vocab_sources s WHERE s.vocab_id = v.id LIMIT 1), '') AS meaning
                FROM vocab_items v
                WHERE v.profile_id = ?
                """,
                (profile_id,),
            ).fetchall()

        heatmap: list[dict[str, Any]] = []
        for offset in range(days - 1, -1, -1):
            d_str = (today - timedelta(days=offset)).isoformat()
            c_cnt = comp_by_day.get(d_str, 0)
            r_cnt = rev_by_day.get(d_str, 0)
            tot = c_cnt + r_cnt
            heatmap.append(
                {
                    "date": d_str,
                    "completions": c_cnt,
                    "reviews": r_cnt,
                    "total": tot,
                    "level": _activity_level(tot),
                }
            )

        all_active_days = {d for d, cnt in (comp_by_day + rev_by_day).items() if cnt > 0}
        streak = 0
        cursor = today
        if cursor.isoformat() not in all_active_days and (cursor - timedelta(days=1)).isoformat() in all_active_days:
            cursor = cursor - timedelta(days=1)
        while cursor.isoformat() in all_active_days:
            streak += 1
            cursor -= timedelta(days=1)

        maturity = {"again_due": 0, "learning": 0, "young": 0, "mature": 0}
        hard_candidates: list[dict[str, Any]] = []
        seen_words: set[str] = set()

        for v in vocab_rows:
            iv = int(v["interval_days"])
            if iv <= 0:
                maturity["again_due"] += 1
            elif iv <= 3:
                maturity["learning"] += 1
            elif iv <= 20:
                maturity["young"] += 1
            else:
                maturity["mature"] += 1

            vid = int(v["id"])
            norm = str(v["normalized_word"])
            seen_words.add(norm)
            score = lapse_by_vocab.get(vid, 0) + typing_mistakes.get(norm, 0)
            if score > 0:
                hard_candidates.append(
                    {
                        "word": str(v["word"]),
                        "phonetic": str(v["phonetic"]),
                        "meaning": str(v["meaning"]),
                        "mistake_score": score,
                        "interval_days": iv,
                    }
                )

        for norm_word, m_cnt in typing_mistakes.items():
            if norm_word not in seen_words and m_cnt > 0:
                hard_candidates.append(
                    {
                        "word": norm_word,
                        "phonetic": "",
                        "meaning": "（来自单词跟打失误记录，建议点击加入生词本）",
                        "mistake_score": m_cnt,
                        "interval_days": 0,
                    }
                )

        hard_candidates.sort(key=lambda x: (-int(x["mistake_score"]), str(x["word"])))

        return {
            "profile_id": profile_id,
            "streak_days": streak,
            "active_days": len(all_active_days),
            "total_completions": len(comp_rows),
            "practice_ms": sum(r["elapsed_ms"] for r in comp_rows),
            "total_reviews": len(rev_rows),
            "total_vocab": len(vocab_rows),
            "maturity": maturity,
            "heatmap": heatmap,
            "hard_words": hard_candidates[:20],
            "retries": retries,
        }
