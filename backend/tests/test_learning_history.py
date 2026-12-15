"""验证学习事件回填、重试、北京时间及错题回练。"""
from pathlib import Path

from app.db.database import Database
from app.services.lesson_service import LessonService
from app.services.profile_service import ProfileService
from app.services.stats_service import StatsService, local_day

PACKS = Path(__file__).resolve().parents[2] / "content" / "packs"


def setup_course(tmp_path, pack):
    db = Database(tmp_path / "learning.db")
    ProfileService(db).ensure_default_profiles()
    lessons = LessonService(db, PACKS)
    lessons.import_pack_file(PACKS / pack / "lesson.json")
    return db, lessons


def test_migration_and_retry(tmp_path):
    db, lessons = setup_course(tmp_path, "primary-vocab-01")
    profile, pack = "kids-demo", "primary-vocab-01"
    lesson = lessons.get_lesson_detail(pack, profile)["lesson"]
    item = lesson["items"][0]["id"]
    with db.transaction() as conn:
        conn.execute("DELETE FROM study_migrations")
        conn.execute("INSERT INTO lesson_item_completions VALUES (?, ?, ?, ?, ?, ?)",
                     (profile, pack, lesson["version"], item, "{}", "2020-05-01T16:00:00+00:00"))
    db.init_schema()
    db.init_schema()
    assert StatsService(db).get_overview(profile)["total_completions"] == 1
    answer = {"word": "book", "mistakes": 2}
    first = lessons.complete_item(profile, pack, item, answer, event_key="first", elapsed_ms=3500)
    lessons.complete_item(profile, pack, item, {"word": "book"}, event_key="second", elapsed_ms=1250)
    retry = lessons.complete_item(profile, pack, item, answer, event_key="first")
    assert retry["completed_at"] == first["completed_at"]
    assert lessons.get_lesson_detail(pack, profile)["completions"][item]["answer"] == {"word": "book"}
    stats = StatsService(db).get_overview(profile)
    assert stats["total_completions"] == 3 and stats["practice_ms"] == 4750
    assert stats["hard_words"][0]["mistake_score"] == 2
    assert lessons.get_learning_path(profile, ["primary"])["today"] == [
        {"n": 1, "stage": "primary", "module": "vocabulary", "elapsed": 4750}
    ]
    assert not lessons.get_learning_path("cet4-demo", ["cet4"])["today"]
    assert local_day("2026-12-13T15:59:59+00:00") == "2026-12-13"
    assert local_day("2026-12-13T16:00:00+00:00") == "2026-12-14"


def test_grammar_retry_and_permission(tmp_path):
    pack, profile = "primary-grammar-01", "kids-demo"
    db, lessons = setup_course(tmp_path, pack)
    item = lessons.get_lesson_detail(pack, profile)["lesson"]["items"][0]
    wrong = next(o["id"] for o in item["options"] if o["id"] != item["correct_option"])
    result = lessons.complete_item(profile, pack, item["id"], {"selected": wrong, "correct": True})
    assert not result["completed"] and not result["completed_count"]
    assert not lessons.get_learning_path(profile, ["primary"])["today"]
    assert StatsService(db).get_overview(profile)["retries"][0]["item_id"] == item["id"]
    assert not StatsService(db).get_overview(profile, allowed_stages=["cet6"])["retries"]
    lessons.complete_item(profile, pack, item["id"], {"selected": item["correct_option"]})
    assert not StatsService(db).get_overview(profile)["retries"]


def test_reading_grading(tmp_path):
    pack, profile = "ielts-read-01", "cet4-demo"
    db, lessons = setup_course(tmp_path, pack)
    item = lessons.get_lesson_detail(pack, profile)["lesson"]["items"][0]
    attempt = lessons.complete_item(profile, pack, item["id"], {"score": 100, "answers": {}})
    assert attempt["answer"]["score"] == 0
    assert StatsService(db).get_overview(profile)["retries"]
    answers = {q["id"]: q["correct_option"] for q in item["rc_questions"]}
    lessons.complete_item(profile, pack, item["id"], {"answers": answers})
    assert not StatsService(db).get_overview(profile)["retries"]
