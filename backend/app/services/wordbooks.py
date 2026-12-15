"""档案私有词书。首次练习才创建词卡，跨书共用同一档案的 FSRS 排期。"""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.services.vocab_service import VocabService, normalize_word

BEIJING = timezone(timedelta(hours=8))
_JOIN = """
    FROM wordbooks b JOIN wordbook_entries e ON e.book_id=b.id AND e.ordinal>=0
    LEFT JOIN vocab_items v ON v.profile_id=b.profile_id AND v.normalized_word=e.normalized_word
"""
_DUE = "e.learned_at IS NOT NULL AND v.next_review_at <= :now"
_MASTERED = "e.learned_at IS NOT NULL AND v.interval_days >= 21 AND e.wrong=0"


class Wordbooks:
    def __init__(self, vocab: VocabService):
        self.vocab = vocab
        self.db = vocab.db

    @staticmethod
    def _owned(conn, profile, book):
        row = conn.execute("SELECT * FROM wordbooks WHERE id=? AND profile_id=?", (book, profile)).fetchone()
        if row is None:
            raise KeyError("未找到词书")
        return row

    def read(self, profile: str, book: str = ""):
        now = datetime.now(timezone.utc)
        start = now.astimezone(BEIJING).replace(hour=0, minute=0, second=0, microsecond=0)
        params = dict(profile=profile, book=book, now=now.isoformat(), start=start.astimezone(timezone.utc).isoformat())
        with self.db.transaction() as conn:
            conn.execute("BEGIN")
            rows = conn.execute(f"""
                SELECT b.*, count(*) total, count(e.learned_at) learned,
                    count(*) FILTER(WHERE e.learned_at>=:start) today,
                    count(*) FILTER(WHERE {_DUE}) due,
                    count(*) FILTER(WHERE {_MASTERED}) mastered, sum(e.wrong) wrong
                {_JOIN}
                WHERE b.profile_id=:profile AND (:book='' OR b.id=:book)
                GROUP BY b.id ORDER BY b.updated_at DESC
            """, params).fetchall()
            result = [dict(r) | {"trashed": bool(r["trashed"])} for r in rows]
            if not book:
                return result
            if not result:
                raise KeyError("未找到词书")
            entries = conn.execute(f"""
                SELECT e.id,e.word,e.phonetic,e.meaning,e.example,e.wrong,
                    e.learned_at IS NOT NULL learned, ({_DUE}) due, ({_MASTERED}) mastered
                {_JOIN}
                WHERE b.profile_id=:profile AND b.id=:book ORDER BY e.ordinal
            """, params)
            words = [dict(r) | {k: bool(r[k]) for k in ("learned","wrong","due","mastered")} for r in entries]
            return result[0] | {"words": words}

    def save(self, profile, book, settings, words):
        now = datetime.now(timezone.utc).isoformat()
        fields = (settings["title"], settings["category"], settings["cover"],
                  settings["unit_size"], settings["daily_goal"], now)
        terms = {}
        for w in words:
            terms.setdefault(normalize_word(w["word"]), w)
        with self.db.transaction() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if book:
                current = self._owned(conn, profile, book)
                if current["trashed"] or current["revision"] != settings["revision"]:
                    raise ValueError("词书在其他页面已更改，请重新打开后编辑。")
                conn.execute("""UPDATE wordbooks SET title=?,category=?,cover=?,unit_size=?,daily_goal=?,
                    updated_at=?,revision=revision+1 WHERE id=?""", (*fields, book))
                # 移出的词不抹去练习历史，重新添加同词可恢复。
                conn.execute("UPDATE wordbook_entries SET ordinal=-1 WHERE book_id=?", (book,))
            else:
                book = uuid4().hex
                conn.execute("""INSERT INTO wordbooks(id,profile_id,title,category,cover,unit_size,daily_goal,updated_at)
                                VALUES(?,?,?,?,?,?,?,?)""", (book, profile, *fields))
            conn.executemany("""
                INSERT INTO wordbook_entries(book_id,normalized_word,word,phonetic,meaning,example,ordinal)
                VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(book_id,normalized_word) DO UPDATE SET
                  word=excluded.word,phonetic=excluded.phonetic,meaning=excluded.meaning,
                  example=excluded.example,ordinal=excluded.ordinal
            """, ((book,norm,w["word"],w["phonetic"],w["meaning"],w["example"],i)
                  for i,(norm,w) in enumerate(terms.items())))
            conn.execute("""
                UPDATE vocab_sources AS s SET meaning=e.meaning,source_sentence=e.example
                FROM wordbook_entries e WHERE s.lesson_id=? AND s.item_id=CAST(e.id AS TEXT)
                AND e.book_id=? AND e.ordinal>=0 AND e.learned_at IS NOT NULL
            """, ("wordbook-"+book,book))
        return {"id": book}

    def trash(self, profile, book, trashed):
        with self.db.transaction() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._owned(conn, profile, book)
            conn.execute("UPDATE wordbooks SET trashed=?,revision=revision+1 WHERE id=?", (trashed,book))
        return {"ok": True}

    def answer(self, profile, book, entry, correct, rating, submission_id):
        now = datetime.now(timezone.utc).isoformat()
        with self.db.transaction() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if self._owned(conn, profile, book)["trashed"]:
                raise ValueError("请先恢复词书。")
            w = conn.execute("SELECT * FROM wordbook_entries WHERE id=? AND book_id=? AND ordinal>=0",
                             (entry,book)).fetchone()
            if not w:
                raise KeyError("词条已移出或不存在")
            prev = conn.execute("SELECT * FROM wordbook_attempts WHERE submission_id=?", (submission_id,)).fetchone()
            if prev:
                if (prev["entry_id"], prev["correct"], prev["rating"]) != (entry, correct, rating):
                    raise ValueError("提交编号已使用。")
                return {"duplicate": True}
            if rating:
                card = conn.execute("SELECT id, next_review_at FROM vocab_items WHERE profile_id=? AND normalized_word=?",
                                    (profile,w["normalized_word"])).fetchone()
                if not w["learned_at"] or not card or card["next_review_at"] > now:
                    raise ValueError("这张卡片尚未到期或已复习，请返回词书刷新。")
                reviewed = self.vocab.submit_review("wb-"+submission_id, profile, card["id"], rating, connection=conn)
                if reviewed["duplicate"]:
                    raise ValueError("提交编号已使用。")
            elif not w["learned_at"]:
                self.vocab.collect_word(profile, w["word"], w["phonetic"], w["meaning"],
                                        "wordbook-"+book, str(entry), w["example"], connection=conn)
            conn.execute("INSERT INTO wordbook_attempts VALUES(?,?,?,?,?)",
                         (submission_id,entry,correct,rating,now))
            conn.execute("UPDATE wordbook_entries SET learned_at=coalesce(learned_at,?),wrong=? WHERE id=?",
                         (now,not correct,entry))
            conn.execute("UPDATE wordbooks SET updated_at=? WHERE id=?", (now,book))
        return {"duplicate": False}
