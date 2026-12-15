"""词光扩展的批量查询、离线图解与缺省降级。"""
import sqlite3
from pathlib import Path

from app.services.dictionary_service import DictionaryService
from app.services.word_atlas_service import WordAtlasService

ROOT = Path(__file__).resolve().parents[2] / "content"


def test_batch_notes(tmp_path):
    folder = tmp_path / "dict"
    folder.mkdir()
    with sqlite3.connect(folder / "ecdict.sqlite") as conn:
        conn.execute("create table entries (word text, tag text, collins integer)")
        conn.execute("insert into entries values ('on','ielts',5)")
    dictionary = DictionaryService(None, ROOT / "packs", tmp_path)
    service = WordAtlasService(ROOT / "word-atlas", dictionary)
    cards = [{"type": "vocab_drill", "word": "ON", "example": "old definition"},
             {"type": "vocab_drill", "word": "unknown-xxxx"},
             {"type": "sentence_shadow"}]
    result = service.enrich({"lesson": {"items": cards}})
    notes = result["lesson"]["items"][0]["study"]
    assert notes["tag"] == "雅思" and notes["collins"] == 5
    assert notes["atlas"] and notes["examples"][0][1] and notes["phrases"]
    assert notes["image"] == "/api/word-atlas/image/on"
    assert service.image_path("../library") is None
    assert cards[0]["example"] == "old definition"
    assert cards[1]["study"] == {}
    assert "study" not in cards[2]


def test_notes_without_atlas_or_dictionary(tmp_path):
    service = WordAtlasService(tmp_path, DictionaryService(None, tmp_path))
    card = {"type": "vocab_drill", "word": "on"}
    service.enrich({"lesson": {"items": [card]}})
    assert card["study"] == {}
