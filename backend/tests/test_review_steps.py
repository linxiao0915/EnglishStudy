"""分钟级复习、学习记录聚合与重试兼容性。"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from fsrs import Card

from app.db.database import Database
from app.services.profile_service import ProfileService
from app.services.vocab_service import VocabService


def make_service(tmp_path):
    db = Database(tmp_path / "review.db")
    ProfileService(db).ensure_default_profiles()
    service = VocabService(db)
    card = service.collect_word("cet4-demo", "Train", "", "火车", "lesson", "first", "")
    return service, card["card"]["id"]


def test_review_steps_preview_and_timing(tmp_path):
    service, cid = make_service(tmp_path)
    profile = "cet4-demo"
    preview = service.list_vocab(profile, due_only=True)[0]["preview_seconds"]
    assert preview["again"] == 60
    assert preview["good"] == 600
    assert preview["again"] < preview["hard"] < preview["good"] < preview["easy"]
    for index, rating in enumerate(("forgot", "remembered", "easy", "again")):
        result = service.submit_review(f"review-{index}", profile, cid, rating)
        saved = result["vocab"]
        due = datetime.fromisoformat(saved["next_review_at"])
        assert Card.from_json(saved["fsrs_state_json"]).due == due
        duration = due - datetime.fromisoformat(result["log"]["reviewed_at"])
        if rating == "easy":
            assert duration.days >= 1
        else:
            assert duration.total_seconds() == (60 if rating == "forgot" else 600)
            assert saved["interval_days"] == 0
        assert not service.list_vocab(profile, due_only=True)


def test_practice_counts_and_parallel_retry(tmp_path):
    service, cid = make_service(tmp_path)
    profile = "cet4-demo"
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda _: service.submit_review("retry", profile, cid, "hard"), range(2)))
    assert sorted(r["duplicate"] for r in responses) == [False, True]
    with service.db.transaction() as conn:
        conn.executemany(
            """INSERT INTO learning_events
            (profile_id, lesson_id, lesson_version, item_id, answer_json, completed_at)
            VALUES (?, 'lesson', '1', 'first', '{"word":"train","mistakes":3}', ?)""",
            [(profile, datetime.now(timezone.utc).isoformat()), (profile, '2020-01-01T00:00:00+00:00'),
             ('kids-demo', datetime.now(timezone.utc).isoformat())],
        )
    assert "today_misses" not in service.list_vocab(profile)[0]
    card = service.list_vocab(profile, with_practice=True)[0]
    assert card["today_misses"] == 1
    assert card["hard_count"] == 3
