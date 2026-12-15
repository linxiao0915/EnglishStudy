"""按课包批量注入 ECDICT 标签及 Word Atlas 扩展内容，不改写原始课包。"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
from pathlib import Path
from typing import Any

from app.services.dictionary_service import DictionaryService, format_tags


class WordAtlasService:
    def __init__(self, directory: Path, dictionary: DictionaryService) -> None:
        self.directory = directory
        self.dictionary = dictionary
        self.entries: dict[str, dict] = {}
        source = directory / "word-atlas.json"
        if source.is_file():
            try:
                rows = json.loads(source.read_text(encoding="utf-8"))
                self.entries = {self._key(r["w"]): r for r in rows}
            except (ValueError, OSError, KeyError, TypeError, AttributeError):
                logging.exception("扩展词库加载失败，继续使用课包和本地词典")
        self.image_ids = {r.get("id") for r in self.entries.values()}

    @staticmethod
    def _key(word: str) -> str:
        return " ".join(word.casefold().split())

    def image_path(self, image_id: str) -> Path | None:
        if image_id not in self.image_ids or not re.fullmatch(r"[a-z0-9_-]+", image_id):
            return None
        path = self.directory / "img" / f"{image_id}.webp"
        return path if path.is_file() else None

    def _tags(self, words: list[str]) -> dict[str, dict]:
        labels = {}
        models = self.dictionary.models_dir
        if not models or not self.dictionary.is_ecdict_ready():
            return labels
        uri = (models / "dict" / "ecdict.sqlite").resolve().as_uri() + "?mode=ro"
        try:
            conn = sqlite3.connect(uri, uri=True)
            try:
                for i in range(0, len(words), 400):
                    chunk = words[i:i + 400]
                    binds = ",".join("?" for _ in chunk)
                    for word, tag, stars in conn.execute(
                        f"SELECT word, tag, collins FROM entries WHERE word COLLATE NOCASE IN ({binds})", chunk
                    ):
                        labels[self._key(word)] = {"tag": format_tags(tag), "collins": int(stars or 0)}
            finally:
                conn.close()
        except sqlite3.Error:
            logging.exception("批量词典查询失败")
        return labels

    def enrich(self, detail: dict[str, Any]) -> dict[str, Any]:
        cards = [i for i in detail["lesson"]["items"] if i["type"] == "vocab_drill" and i.get("word")]
        if not cards:
            return detail
        tags = self._tags(list({self._key(i["word"]) for i in cards}))
        for card in cards:
            key = self._key(card["word"])
            notes = dict(tags.get(key, {}))
            row = self.entries.get(key)
            if row:
                notes.update(
                    atlas=True, uk=row["uk"], us=row["us"], level=row["cefr"],
                    examples=[[ex["en"], ex["zh"]] for ex in row["ex"]],
                    phrases=row["col"], tip=row["tip"], family=row["fam"],
                    synonyms=row["syn"], antonyms=row["ant"],
                )
                if self.image_path(row["id"]):
                    notes["image"] = f"/api/word-atlas/image/{row['id']}"
            card["study"] = notes
        return detail
