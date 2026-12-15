"""自制教材编辑、归档与导入使用独立临时数据库。"""

import json
from io import BytesIO
from unittest.mock import Mock
from zipfile import ZipFile

import pytest

from app.db.database import Database
from app.services.custom_pack_service import CustomPackService
from app.services.lesson_service import LessonService, compute_payload_hash

STAGES = ["cet4"]


@pytest.fixture
def service(tmp_path):
    db = Database(tmp_path / "test.db")
    with db.transaction() as conn:
        conn.execute("INSERT INTO profiles(id,name,stage,created_at) VALUES ('p','Tester','cet4','now')")
    packs = tmp_path / "packs"
    dictionary = Mock()
    dictionary.lookup.return_value = {}
    return CustomPackService(packs, LessonService(db, packs), dictionary, Mock())


def test_edit_text_preserves_progress_and_rejects_stale_revision(service, tmp_path, monkeypatch):
    lesson = service.create_from_text("Title", "cet4", "Greetings.", STAGES)["lesson_id"]
    file = service.packs_dir / lesson / "lesson.json"
    revision = compute_payload_hash(json.loads(file.read_text(encoding="utf8")))
    service.lesson_service.complete_item("p", lesson, lesson + "-p1", {"finished": True})
    lines = [{"text": "We are learning English.", "translation": "我们在学英语。"}, {"text": "Yes!"}]
    result = service.edit_pack(lesson, STAGES, "New", lines, revision)
    detail = service.lesson_service.get_lesson_detail(lesson, "p")
    assert detail["completions"][lesson + "-p1"]["answer"]["finished"]
    passage, dictation = detail["lesson"]["items"]
    assert passage["tts_text"] == "We are learning English. Yes!"
    assert dictation["answer_text"] == lines[0]["text"]
    assert dictation["translation"] == lines[0]["translation"]
    assert detail["lesson"]["version"] == "1.0.1"
    assert result["revision"] == compute_payload_hash(detail["lesson"])
    assert service.edit_pack(lesson, STAGES, "New", lines, result["revision"]) == result
    with pytest.raises(ValueError, match="已经更新"):
        service.edit_pack(lesson, STAGES, "Title", lines, revision)
    with pytest.raises(PermissionError):
        service.edit_pack(lesson, ["primary"], "Title", lines, result["revision"])
    path = tmp_path / "text.zip"
    service.export_pack(lesson, STAGES, path)
    with path.open("rb") as source:
        duplicate = service.import_archive(source, STAGES)["lesson_id"]
    assert duplicate != lesson
    copy = service.lesson_service.get_lesson_detail(duplicate, "p")
    assert not copy["completions"]
    assert copy["lesson"]["items"][0]["sentences"][0]["translation"] == lines[0]["translation"]
    assert copy["lesson"]["items"][0]["id"] == duplicate + "-p1"
    before = file.read_bytes()
    monkeypatch.setattr(service.lesson_service, "import_pack_file", Mock(side_effect=RuntimeError))
    with pytest.raises(RuntimeError):
        service.edit_pack(lesson, STAGES, "Failed", lines, result["revision"])
    assert file.read_bytes() == before


def test_audio_edit_export_and_duplicate(service, tmp_path):
    lesson = service.create_from_audio(
        "Song", "cet4", "original.wav", b"original", "00:00:01,250 --> 00:00:03,200\nHi", STAGES,
    )["lesson_id"]
    payload = service.lesson_service.get_lesson_detail(lesson, "p")["lesson"]
    revision = compute_payload_hash(payload)
    with pytest.raises(ValueError, match="数量"):
        service.edit_pack(lesson, STAGES, "New", [{"text": "Hi"}, {"text": "Second"}], revision)
    service.edit_pack(lesson, STAGES, "New", [{"text": "Hello", "translation": "你好"}], revision)
    path = tmp_path / "audio.zip"
    with pytest.raises(PermissionError):
        service.export_pack(lesson, ["primary"], path)
    service.export_pack(lesson, STAGES, path)
    with path.open("rb") as source, pytest.raises(PermissionError):
        service.import_archive(source, ["primary"])
    with path.open("rb") as source:
        copy = service.import_archive(source, STAGES)["lesson_id"]
    duplicate = service.lesson_service.get_lesson_detail(copy, "p")["lesson"]
    assert duplicate["title"] == "New"
    for item in duplicate["items"]:
        assert (service.packs_dir / copy / item["audio"]).read_bytes() == b"original"
        assert item["sentences"] == [{"id": copy + "-s1", "start_ms": 1250, "end_ms": 3200,
                                     "text": "Hello", "translation": "你好"}]


def test_archive_rejects_unexpected_files(service, tmp_path):
    stream = BytesIO()
    with ZipFile(stream, "w") as zip_file:
        zip_file.writestr("textbook.json", json.dumps({
            "format": "EnglishStudy/1", "title": "Invalid", "stage": "cet4",
            "lines": [{"text": "Hello"}], "audio": "../../other.wav",
        }))
        zip_file.writestr("../../other.wav", b"other")
    for source in (stream, BytesIO(b"not a zip")):
        with pytest.raises(ValueError):
            service.import_archive(source, STAGES)
    assert not list(service.packs_dir.iterdir())
    assert not (tmp_path / "other.wav").exists()

def test_sentence_ids_follow_unchanged_text(service):
    lesson = service.create_from_text("Test", "cet4", "One. Two.", STAGES)["lesson_id"]
    old = service.lesson_service.get_lesson_detail(lesson, "p")["lesson"]
    service.edit_pack(lesson, STAGES, "Test", [{"text": "Two."}, {"text": "New."}], compute_payload_hash(old))
    new = service.lesson_service.get_lesson_detail(lesson, "p")["lesson"]
    before, after = [x["items"][0]["sentences"] for x in (old, new)]
    assert after[0]["id"] == before[1]["id"]
    assert after[1]["id"] not in {s["id"] for s in before}
