"""EnglishStudy 核心业务与验收级自动化测试套件。

覆盖验收项：
1. 两节课包幂等导入，及已有学习记录时同版本篡改内容拒绝覆盖保护。
2. 多档案完全隔离（进度、生词、私密录音跨档案访问拒绝）。
3. 双会话分别完成同一课不同题目，按题累加不互相覆盖。
4. 生词按档案去重，且同一单词跨语境/课文保留各自来源句与释义。
5. 复习两档排期（forgot / remembered）与 submission_id 重复提交幂等性。
6. 录音上传、回听、删除，及应用重启后进度与录音持久化。
7. 停写完整备份在干净目录恢复后全部可用；破损备份包被严格拒绝且不改动现有数据。
8. 局域网模式家庭口令校验。
"""

from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import AppSettings
from app.db.backup import BackupValidationError, create_full_backup, restore_full_backup
from app.main import create_app
from app.services.lesson_service import LessonConflictError, LessonService

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_PACKS = REPO_ROOT / "content" / "packs"


CORE_TEST_PACKS = (
    "kids-stationery-01",
    "cet4-campus-01",
    "primary-phonics-01",
    "primary-phonics-02",
    "primary-vocab-01",
    "primary-vocab-02",
    "primary-grammar-01",
    "primary-grammar-02",
    "primary-speaking-01",
    "exam-phonetics-01",
    "exam-phonetics-02",
    "exam-vocab-01",
    "exam-vocab-02",
    "exam-grammar-01",
    "ielts-speaking-01",
    "ielts-speaking-02",
)


def make_test_settings(tmp_path: Path, lan_mode: bool = False, passcode: str = "") -> AppSettings:
    """为每个测试用例构造完全隔离的临时目录与核心课包副本（避免重复复制上千词库目录）。"""
    packs_copy = tmp_path / "packs"
    packs_copy.mkdir(parents=True, exist_ok=True)
    for pack_name in CORE_TEST_PACKS:
        src = SOURCE_PACKS / pack_name
        if src.exists():
            shutil.copytree(src, packs_copy / pack_name)
    data_dir = tmp_path / "data"
    return AppSettings(
        root_dir=tmp_path,
        data_dir=data_dir,
        db_path=data_dir / "english_study.db",
        recordings_dir=data_dir / "recordings",
        backups_dir=data_dir / "backups",
        packs_dir=packs_copy,
        frontend_dist_dir=tmp_path / "nonexistent_dist",
        host="127.0.0.1",
        port=8000,
        lan_mode=lan_mode,
        family_passcode=passcode,
    )


def test_pack_import_idempotent_and_version_guard(tmp_path: Path) -> None:
    """验证两节课包幂等导入，以及已有学习记录后同版本篡改会被拒绝。"""
    settings = make_test_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)

    res = client.post("/api/lessons/import")
    assert res.status_code == 200
    statuses = {item["id"]: item["status"] for item in res.json()}
    assert len(statuses) == 16
    assert all(st == "unchanged" for st in statuses.values())

    # 为 kids 课包产生一条学习记录
    c_res = client.post(
        "/api/lessons/kids-stationery-01/items/kids-q1/complete",
        json={"profile_id": "kids-demo", "answer": {"selected": "pencil"}},
    )
    assert c_res.status_code == 200

    # 修改课包内容但不升级 version，应被保护拒绝
    pack_file = settings.packs_dir / "kids-stationery-01" / "lesson.json"
    payload = json.loads(pack_file.read_text(encoding="utf-8"))
    payload["title"] = "Tampered Without Version Bump"
    pack_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    conflict_res = client.post("/api/lessons/import")
    assert conflict_res.status_code == 409

    # 升级 version 后允许正常更新
    payload["version"] = "1.1.0"
    pack_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    ok_res = client.post("/api/lessons/import")
    assert ok_res.status_code == 200


def test_two_sessions_accumulate_progress_and_isolate_profiles(tmp_path: Path) -> None:
    """验证双会话分别做不同题不覆盖，且两个档案进度完全隔离。"""
    settings = make_test_settings(tmp_path)
    app = create_app(settings)
    session_a = TestClient(app)
    session_b = TestClient(app)

    r1 = session_a.post(
        "/api/lessons/cet4-campus-01/items/cet4-p1/complete",
        json={"profile_id": "cet4-demo", "answer": {"read": True}},
    )
    r2 = session_b.post(
        "/api/lessons/cet4-campus-01/items/cet4-d1/complete",
        json={"profile_id": "cet4-demo", "answer": {"correct": True}},
    )
    assert r1.status_code == 200
    assert r2.status_code == 200

    detail = session_a.get("/api/lessons/cet4-campus-01", params={"profile_id": "cet4-demo"}).json()
    assert set(detail["completions"].keys()) == {"cet4-p1", "cet4-d1"}

    # kids-demo 档案无权访问 CET-4 课包，必须返回 403
    kids_forbidden = session_a.get("/api/lessons/cet4-campus-01", params={"profile_id": "kids-demo"})
    assert kids_forbidden.status_code == 403

    # 同为 cet4 学段的新档案也看不到 cet4-demo 的进度（档案数据完全隔离）
    session_a.post("/api/profiles", json={"id": "cet4-other", "name": "四级同学B", "stage": "cet4"})
    other_detail = session_a.get("/api/lessons/cet4-campus-01", params={"profile_id": "cet4-other"}).json()
    assert other_detail["completions"] == {}


def test_vocab_dedup_multi_sources_and_idempotent_review(tmp_path: Path) -> None:
    """验证生词去重、多来源句保留，以及重复 submission_id 仅产生 1 条日志。"""
    settings = make_test_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)

    first = client.post(
        "/api/vocab",
        json={
            "profile_id": "cet4-demo",
            "word": "Balance",
            "phonetic": "/ˈbæləns/",
            "meaning": "v. 权衡；使保持平衡",
            "lesson_id": "cet4-campus-01",
            "item_id": "cet4-p1",
            "source_sentence": "Many university libraries now balance quiet print collections.",
        },
    )
    second = client.post(
        "/api/vocab",
        json={
            "profile_id": "cet4-demo",
            "word": "balance",
            "phonetic": "/ˈbæləns/",
            "meaning": "n. 平衡；均衡",
            "lesson_id": "cet4-campus-01",
            "item_id": "cet4-s1",
            "source_sentence": "A healthy balance helps students stay focused.",
        },
    )
    assert first.status_code == 200 and first.json()["created"] is True
    assert second.status_code == 200 and second.json()["created"] is False

    cards = client.get("/api/vocab", params={"profile_id": "cet4-demo"}).json()
    assert len(cards) == 1
    assert len(cards[0]["sources"]) == 2
    vocab_id = cards[0]["id"]

    # 同一 submission_id 重复提交两次复习，只允许推进一次间隔，且记录 FSRS 状态
    sub_id = "sub-idempotent-0001"
    rev1 = client.post(
        "/api/review/submit",
        json={
            "submission_id": sub_id,
            "profile_id": "cet4-demo",
            "vocab_id": vocab_id,
            "rating": "remembered",
        },
    )
    rev2 = client.post(
        "/api/review/submit",
        json={
            "submission_id": sub_id,
            "profile_id": "cet4-demo",
            "vocab_id": vocab_id,
            "rating": "remembered",
        },
    )
    assert rev1.status_code == 200 and rev1.json()["duplicate"] is False
    first_interval = rev1.json()["vocab"]["interval_days"]
    from datetime import datetime
    assert first_interval == 0
    due = datetime.fromisoformat(rev1.json()["vocab"]["next_review_at"])
    reviewed = datetime.fromisoformat(rev1.json()["log"]["reviewed_at"])
    assert (due - reviewed).total_seconds() == 600
    assert rev1.json()["log"]["algorithm_version"] == "fsrs-v2"
    assert rev1.json()["vocab"]["fsrs_state_json"] != ""
    assert rev2.status_code == 200 and rev2.json()["duplicate"] is True
    assert rev2.json()["vocab"]["interval_days"] == first_interval

    # FSRS 四档评分为 easy，进一步延长复习间隔
    rev_easy = client.post(
        "/api/review/submit",
        json={
            "submission_id": "sub-idempotent-easy",
            "profile_id": "cet4-demo",
            "vocab_id": vocab_id,
            "rating": "easy",
        },
    )
    assert rev_easy.status_code == 200
    assert rev_easy.json()["vocab"]["interval_days"] >= first_interval

    # 新的 submission_id 评分为 forgot / again，重置回当日队列（0 天）
    rev3 = client.post(
        "/api/review/submit",
        json={
            "submission_id": "sub-idempotent-0002",
            "profile_id": "cet4-demo",
            "vocab_id": vocab_id,
            "rating": "forgot",
        },
    )
    assert rev3.status_code == 200
    assert rev3.json()["vocab"]["interval_days"] == 0


def test_recording_privacy_restart_persistence_and_backup_restore(tmp_path: Path) -> None:
    """验证录音私密权限、重启持久化、干净目录恢复与破损备份包拒绝恢复。"""
    settings = make_test_settings(tmp_path)
    app = create_app(settings)
    client = TestClient(app)

    fake_audio = b"RIFF0000WAVEfmt-mock-audio-payload"
    up = client.post(
        "/api/recordings",
        data={"profile_id": "kids-demo", "lesson_id": "kids-stationery-01", "item_id": "kids-s1", "duration_ms": "1500"},
        files={"audio": ("rec.webm", fake_audio, "audio/webm")},
    )
    assert up.status_code == 200
    rec_id = up.json()["id"]

    # 本档案可回听，跨档案访问必须 403
    ok_audio = client.get(f"/api/recordings/{rec_id}/audio", params={"profile_id": "kids-demo"})
    assert ok_audio.status_code == 200 and ok_audio.content == fake_audio

    forbidden_audio = client.get(f"/api/recordings/{rec_id}/audio", params={"profile_id": "cet4-demo"})
    assert forbidden_audio.status_code == 403

    # 完成一题 + 收藏一词
    client.post(
        "/api/lessons/kids-stationery-01/items/kids-q1/complete",
        json={"profile_id": "kids-demo", "answer": {"selected": "pencil"}},
    )
    client.post(
        "/api/vocab",
        json={
            "profile_id": "kids-demo",
            "word": "pencil",
            "phonetic": "/ˈpensl/",
            "meaning": "n. 铅笔",
            "lesson_id": "kids-stationery-01",
            "item_id": "kids-q1",
            "source_sentence": "Show me your pencil.",
        },
    )

    # 模拟服务重启：重新创建 app 实例，确认进度与录音仍在
    restarted_client = TestClient(create_app(settings))
    assert restarted_client.get(f"/api/recordings/{rec_id}/audio", params={"profile_id": "kids-demo"}).content == fake_audio
    assert len(restarted_client.get("/api/vocab", params={"profile_id": "kids-demo"}).json()) == 1

    # 创建完整备份并在干净目录恢复
    backup_zip = settings.backups_dir / "full_test.zip"
    create_full_backup(settings.db_path, settings.recordings_dir, settings.packs_dir, backup_zip)

    clean_root = tmp_path / "clean_restore_target"
    clean_settings = AppSettings(
        root_dir=clean_root,
        data_dir=clean_root / "data",
        db_path=clean_root / "data" / "english_study.db",
        recordings_dir=clean_root / "data" / "recordings",
        backups_dir=clean_root / "data" / "backups",
        packs_dir=clean_root / "content" / "packs",
        frontend_dist_dir=clean_root / "nonexistent_dist",
        host="127.0.0.1",
        port=8000,
        lan_mode=False,
        family_passcode="",
    )
    restore_full_backup(backup_zip, clean_settings.db_path, clean_settings.recordings_dir, clean_settings.packs_dir)

    restored_client = TestClient(create_app(clean_settings))
    assert restored_client.get(f"/api/recordings/{rec_id}/audio", params={"profile_id": "kids-demo"}).content == fake_audio
    detail = restored_client.get("/api/lessons/kids-stationery-01", params={"profile_id": "kids-demo"}).json()
    assert "kids-q1" in detail["completions"]
    assert len(restored_client.get("/api/vocab", params={"profile_id": "kids-demo"}).json()) == 1

    # 构造篡改/损坏备份包，恢复必须拒绝且不改动现有 clean_settings 数据
    corrupted_zip = settings.backups_dir / "corrupted.zip"
    with zipfile.ZipFile(backup_zip, "r") as zin, zipfile.ZipFile(corrupted_zip, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "db/english_study.db":
                data = b"CORRUPTED_DB_BYTES"
            zout.writestr(item, data)

    with pytest.raises(BackupValidationError):
        restore_full_backup(
            corrupted_zip,
            clean_settings.db_path,
            clean_settings.recordings_dir,
            clean_settings.packs_dir,
        )

    # 确认现有数据毫发无损
    verify_client = TestClient(create_app(clean_settings))
    assert len(verify_client.get("/api/vocab", params={"profile_id": "kids-demo"}).json()) == 1


def test_lan_mode_requires_family_passcode(tmp_path: Path) -> None:
    """验证局域网模式启用家庭口令后，未认证请求被拦截，登录后放行。"""
    settings = make_test_settings(tmp_path, lan_mode=True, passcode="HomeSecret99")
    client = TestClient(create_app(settings))

    assert client.get("/api/profiles").status_code == 401
    assert client.post("/api/auth/login", json={"passcode": "wrong"}).status_code == 401

    login_ok = client.post("/api/auth/login", json={"passcode": "HomeSecret99"})
    assert login_ok.status_code == 200
    assert client.get("/api/profiles").status_code == 200


def test_stage_permission_isolation_and_grant(tmp_path: Path) -> None:
    """验证分级学段权限：小朋友不能看 CET-4，四级默认不看少儿，授权后才可跨学段访问。"""
    settings = make_test_settings(tmp_path)
    client = TestClient(create_app(settings))

    # 1. 小学档案课包列表包含小学 5 大模块共 8 个单元，绝不含四六级/雅思托福内容
    kids_lessons = client.get("/api/lessons", params={"profile_id": "kids-demo"}).json()
    assert {item["id"] for item in kids_lessons} == {
        "primary-phonics-01",
        "primary-phonics-02",
        "primary-vocab-01",
        "primary-vocab-02",
        "primary-grammar-01",
        "primary-grammar-02",
        "kids-stationery-01",
        "primary-speaking-01",
    }

    # 验证学习路径接口按五大模块科学顺序组织且每个模块均有单元
    kids_path = client.get("/api/learning-path", params={"profile_id": "kids-demo"}).json()
    assert [m["id"] for m in kids_path["modules"]] == [
        "phonetics",
        "vocabulary",
        "grammar",
        "reading",
        "listening",
        "speaking",
    ]
    assert all(m["lesson_count"] >= 1 for m in kids_path["modules"] if m["id"] != "reading")
    assert kids_path["recommended_next"]["id"] == "primary-phonics-01"

    # 2. 小学档案直接越权访问 CET-4/IELTS 详情、提交答题、收藏生词、上传录音均返回 403
    assert client.get("/api/lessons/cet4-campus-01", params={"profile_id": "kids-demo"}).status_code == 403
    assert client.get("/api/lessons/exam-vocab-01", params={"profile_id": "kids-demo"}).status_code == 403
    assert (
        client.post(
            "/api/lessons/cet4-campus-01/items/cet4-p1/complete",
            json={"profile_id": "kids-demo", "answer": {"read": True}},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/vocab",
            json={
                "profile_id": "kids-demo",
                "word": "balance",
                "phonetic": "",
                "meaning": "平衡",
                "lesson_id": "cet4-campus-01",
                "item_id": "cet4-p1",
                "source_sentence": "",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/recordings",
            data={"profile_id": "kids-demo", "lesson_id": "cet4-campus-01", "item_id": "cet4-s1", "duration_ms": "500"},
            files={"audio": ("rec.webm", b"abc", "audio/webm")},
        ).status_code
        == 403
    )

    # 3. 备考档案仅包含四六级/雅思托福 5 大模块共 8 个单元，不能越权访问小学课包
    cet4_lessons = client.get("/api/lessons", params={"profile_id": "cet4-demo"}).json()
    assert {item["id"] for item in cet4_lessons} == {
        "exam-phonetics-01",
        "exam-phonetics-02",
        "exam-vocab-01",
        "exam-vocab-02",
        "exam-grammar-01",
        "cet4-campus-01",
        "ielts-speaking-01",
        "ielts-speaking-02",
    }
    assert client.get("/api/lessons/kids-stationery-01", params={"profile_id": "cet4-demo"}).status_code == 403
    assert client.get("/api/lessons/primary-grammar-01", params={"profile_id": "cet4-demo"}).status_code == 403

    # 4. 管理员通过权限接口为 cet4-demo 显式增加 kids/primary 权限后，可同时看到全部 16 个单元
    grant = client.patch(
        "/api/profiles/cet4-demo/permissions",
        json={"allowed_stages": ["cet4", "cet6", "ielts", "toefl", "kids", "primary"]},
    )
    assert grant.status_code == 200
    updated_lessons = client.get("/api/lessons", params={"profile_id": "cet4-demo"}).json()
    assert len(updated_lessons) == 16


def test_profile_pin_parental_lock_and_importers(tmp_path: Path) -> None:
    """验证档案家长锁 PIN 码保护，以及词库批量导入器与 SRT 精听导入器。"""
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    from import_srt_listening import import_srt_to_pack
    from import_vocab_pack import build_vocab_packs, parse_vocab_file

    settings = make_test_settings(tmp_path)
    client = TestClient(create_app(settings))

    # 1. 为成人备考档案设置家长锁 PIN 码
    set_res = client.put("/api/profiles/cet4-demo/pin", json={"current_pin": "", "new_pin": "2468"})
    assert set_res.status_code == 200 and set_res.json()["has_pin"] is True
    assert client.post("/api/profiles/cet4-demo/verify-pin", json={"pin": "0000"}).status_code == 403
    assert client.post("/api/profiles/cet4-demo/verify-pin", json={"pin": "2468"}).status_code == 200
    # 修改或清除必须验证旧 PIN
    assert client.put("/api/profiles/cet4-demo/pin", json={"current_pin": "9999", "new_pin": ""}).status_code == 403
    clear_res = client.put("/api/profiles/cet4-demo/pin", json={"current_pin": "2468", "new_pin": ""})
    assert clear_res.status_code == 200 and clear_res.json()["has_pin"] is False

    # 2. 验证开源词表 JSON 批量切分导入器
    sample_vocab = tmp_path / "kyle_sample.json"
    sample_vocab.write_text(
        json.dumps(
            [
                {"word": "analyze", "translations": [{"type": "v", "translation": "分析"}], "phrases": [{"phrase": "analyze data"}]},
                {"word": "coherent", "translations": [{"type": "adj", "translation": "连贯的"}]},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    entries = parse_vocab_file(sample_vocab)
    created_packs = build_vocab_packs(
        entries=entries,
        packs_dir=settings.packs_dir,
        pack_prefix="cet6-vocab",
        stage="cet6",
        title_prefix="六级词书",
        start_unit=3,
        chunk_size=10,
    )
    assert len(created_packs) == 1

    # 3. 验证 SRT 字幕精听导入器
    sample_srt = tmp_path / "ted.srt"
    sample_srt.write_text(
        "1\n00:00:01,000 --> 00:00:04,000\nConsistent daily practice builds real language fluency.\n\n"
        "2\n00:00:04,500 --> 00:00:08,000\nListening carefully helps you notice natural rhythm.\n",
        encoding="utf-8",
    )
    srt_pack = import_srt_to_pack(
        srt_path=sample_srt,
        packs_dir=settings.packs_dir,
        pack_id="ielts-srt-02",
        stage="ielts",
        title="雅思精听 Unit 2：TED Practice",
        unit_order=2,
    )
    assert srt_pack.is_file()

    # 4. 触发后端导入，两个新生成的课包均可被备考档案立即识别
    imp = client.post("/api/lessons/import")
    assert imp.status_code == 200
    all_exam = client.get("/api/lessons", params={"profile_id": "cet4-demo"}).json()
    ids = {l["id"] for l in all_exam}
    assert "cet6-vocab-03" in ids and "ielts-srt-02" in ids


@pytest.mark.skipif(not (REPO_ROOT / "data/models/asr").exists(), reason="Requires local speech models")
def test_offline_dictionary_stats_and_offline_tts_asr_roundtrip(tmp_path: Path) -> None:
    """验证离线词典词形还原、90天热力图/错词本统计，以及本地离线 ONNX TTS -> faster-whisper ASR 完整闭环。"""
    from dataclasses import replace

    base_settings = make_test_settings(tmp_path)
    settings = replace(base_settings, root_dir=REPO_ROOT)
    app = create_app(settings)
    client = TestClient(app)

    # 1. 健康检查应报告本地离线 TTS 与离线 ASR 引擎均已就绪
    health = client.get("/api/health").json()
    assert health["offline_tts_ready"] is True
    assert health["offline_asr_ready"] is True

    # 2. 离线任意词词典查询（含复数与屈折词形自动还原词根）
    lk1 = client.get("/api/dictionary/lookup", params={"word": "researchers"}).json()
    assert lk1["found"] is True and lk1["word"] == "researcher"
    lk2 = client.get("/api/dictionary/lookup", params={"word": "studied"}).json()
    assert lk2["found"] is True and lk2["word"] == "study"

    # 3. 提交带跟打失误的完成记录 + 生词复习 again，验证学习统计看板与顽固错词本
    client.post(
        "/api/lessons/cet4-campus-01/items/cet4-p1/complete",
        json={"profile_id": "cet4-demo", "answer": {"word": "balance", "mistakes": 3, "accuracy": 75}},
    )
    vocab_res = client.post(
        "/api/vocab",
        json={
            "profile_id": "cet4-demo",
            "word": "balance",
            "phonetic": "/ˈbæləns/",
            "meaning": "n./v. 平衡",
            "lesson_id": "cet4-campus-01",
            "item_id": "cet4-p1",
            "source_sentence": "Balance print and digital reading.",
        },
    ).json()
    client.post(
        "/api/review/submit",
        json={
            "submission_id": "sub-stats-again-001",
            "profile_id": "cet4-demo",
            "vocab_id": vocab_res["card"]["id"],
            "rating": "again",
        },
    )
    stats = client.get("/api/stats/overview", params={"profile_id": "cet4-demo"}).json()
    assert stats["streak_days"] >= 1
    assert stats["total_completions"] == 1
    assert stats["total_reviews"] == 1
    assert len(stats["heatmap"]) == 90
    assert stats["hard_words"][0]["word"] == "balance"
    assert stats["hard_words"][0]["mistake_score"] >= 5

    # 4. 纯本地离线神经网络 TTS (sherpa-onnx) 合成 WAV -> 上传为跟读录音 -> 离线 faster-whisper 评测闭环
    target_sentence = "My mother is an English teacher."
    tts_resp = client.get("/api/tts/speak", params={"text": target_sentence})
    assert tts_resp.status_code == 200
    assert "audio/wav" in tts_resp.headers["content-type"]
    wav_bytes = tts_resp.content
    assert wav_bytes[:4] == b"RIFF" and len(wav_bytes) > 4000

    up = client.post(
        "/api/recordings",
        data={
            "profile_id": "kids-demo",
            "lesson_id": "kids-stationery-01",
            "item_id": "kids-s1",
            "duration_ms": "2200",
        },
        files={"audio": ("offline_sample.wav", wav_bytes, "audio/wav")},
    )
    assert up.status_code == 200
    rec_id = up.json()["id"]

    # 跨档案调用离线评测必须严格返回 403
    forbidden_eval = client.post(
        f"/api/recordings/{rec_id}/evaluate",
        json={"profile_id": "cet4-demo", "expected_text": target_sentence},
    )
    assert forbidden_eval.status_code == 403

    # 本档案调用离线 faster-whisper 评测，应精准识别离线合成语音
    ok_eval = client.post(
        f"/api/recordings/{rec_id}/evaluate",
        json={"profile_id": "kids-demo", "expected_text": target_sentence},
    )
    assert ok_eval.status_code == 200
    eval_body = ok_eval.json()
    assert eval_body["accuracy_percent"] >= 80
    assert "teacher" in eval_body["transcript"].lower()



@pytest.mark.skipif(not (REPO_ROOT / "data/models/dict").exists(), reason="Requires local dictionary and speech models")
def test_ecdict_reading_custom_pack_tsv_and_ai_fallback(tmp_path: Path) -> None:
    """验证 77 万词 ECDICT、阅读理解课包、自制文章建课与越权、Anki TSV 往返、Ollama 缺席降级、英音 TTS。"""
    from dataclasses import replace

    base = make_test_settings(tmp_path)
    for name in ("cet4-read-01", "primary-read-01"):
        shutil.copytree(SOURCE_PACKS / name, base.packs_dir / name)
    app = create_app(replace(base, root_dir=REPO_ROOT))
    client = TestClient(app)

    health = client.get("/api/health").json()
    assert health["ecdict_ready"] is True
    assert "uk" in health["offline_accents"]

    lk = client.get("/api/dictionary/lookup", params={"word": "analyzed"}).json()
    assert lk["found"] is True and lk["meaning"]

    # 阅读模块权限隔离
    kids_lessons = {l["id"] for l in client.get("/api/lessons", params={"profile_id": "kids-demo", "module": "reading"}).json()}
    adult_lessons = {l["id"] for l in client.get("/api/lessons", params={"profile_id": "cet4-demo", "module": "reading"}).json()}
    assert "primary-read-01" in kids_lessons and "cet4-read-01" not in kids_lessons
    assert "cet4-read-01" in adult_lessons and "primary-read-01" not in adult_lessons

    # 自制文章建课：合法学段成功，越权学段 403
    ok = client.post("/api/custom-packs/text", json={
        "profile_id": "cet4-demo", "title": "Self made", "stage": "cet4",
        "text": "Researchers analyzed learning habits carefully. Consistent practice improves retention."})
    assert ok.status_code == 200 and ok.json()["sentence_count"] == 2
    bad = client.post("/api/custom-packs/text", json={
        "profile_id": "kids-demo", "title": "Hack", "stage": "cet4",
        "text": "This should be rejected for kids."})
    assert bad.status_code == 403

    # Anki TSV 往返
    client.post("/api/vocab/import-tsv", json={"profile_id": "cet4-demo", "tsv_text": "resilient\t/rɪˈzɪliənt/\t有韧性的\tShe is resilient."})
    tsv = client.get("/api/vocab/export-tsv", params={"profile_id": "cet4-demo"})
    assert tsv.status_code == 200 and "resilient" in tsv.text

    # Ollama 未运行时优雅降级
    assert "available" in client.get("/api/ai/status").json()

    # 英音 TTS 返回 WAV
    uk = client.get("/api/tts/speak", params={"text": "Hello world", "accent": "uk"})
    assert uk.status_code == 200 and uk.content[:4] == b"RIFF"

def test_library_state_archive_and_profile_isolation(tmp_path: Path):
    settings = make_test_settings(tmp_path)
    client = TestClient(create_app(settings))
    params = {"profile_id": "cet4-demo"}
    lesson = client.post("/api/custom-packs/text", json={
        **params, "stage": "cet4", "title": "First", "text": "Read this sentence. Practice every day."
    }).json()["lesson_id"]
    url = "/api/library/" + lesson
    assert client.post("/api/profiles", json={"id": "peer", "stage": "cet4", "name": "Peer"}).is_success
    assert client.patch(url, params={"profile_id": "kids-demo"}, json={"favorite": True}).status_code == 403
    assert client.patch("/api/library/cet4-campus-01", params=params, json={"trashed": True}).status_code == 404
    for pos in [0, 1]:
        assert client.put(url + "/position", params=params, json={
            "mode": "shadow", "position": pos, "session_id": "same"
        }).is_success
    assert client.patch(url, params=params, json={"favorite": True, "folder": "English", "trashed": True}).is_success
    client = TestClient(create_app(settings))
    book, = client.get("/api/library", params=params).json()
    assert book["favorite"] and book["trashed"] and book["folder"] == "English"
    assert book["visits"] == 1 and book["position"] == 1 and book["mode"] == "shadow"
    assert lesson not in client.get("/api/learning-path", params=params).text
    peer, = client.get("/api/library", params={"profile_id": "peer"}).json()
    assert not peer["trashed"] and not peer["favorite"] and not peer["folder"] and peer["visits"] == 0
    assert client.patch(url, params=params, json={"trashed": False}).is_success
    assert lesson in client.get("/api/learning-path", params=params).text
    archive = client.get(url + "/export", params=params)
    assert archive.is_success
    assert client.post("/api/library/import", params=params, files={"archive": ("sample.zip", archive.content)}).json()["lesson_id"] != lesson
    assert client.post("/api/library/import", params=params, files={"archive": ("bad.zip", b"broken")}).status_code == 400


def test_wordbook_lifecycle(tmp_path):
    settings = make_test_settings(tmp_path)
    client = TestClient(create_app(settings))
    base = "/api/wordbooks"
    params = {"profile_id":"cet4-demo"}
    other = {"profile_id":"kids-demo"}
    preview = client.post(base+"/preview", params=params, files={"file":("list.txt", b"apple\npear\nApple")})
    assert preview.status_code == 200 and preview.json()["duplicates"] == 1
    data = {"title":"My Words","words":preview.json()["words"]}
    url = base+"/"+client.post(base,params=params,json=data).json()["id"]
    assert client.get(url,params=other).status_code == 404
    assert not client.get(base,params=other).json()
    def read():
        return client.get(url,params=params).json()
    before = read()
    assert before["total"] == 2 and not before["learned"] and not before["due"]
    assert not client.get("/api/vocab",params=params).json()
    w = before["words"][0]
    answer = {"entry":w["id"], "correct":False,"submission_id":"try1"}
    assert client.post(url+"/answer",params=other,json=answer).status_code == 404
    assert client.post(url+"/answer",params=params,json=answer).is_success
    assert client.post(url+"/answer",params=params,json=answer).json()["duplicate"]
    assert read()["today"] == read()["wrong"] == read()["due"] == 1
    card = dict(answer,correct=True,rating="easy",submission_id="rate")
    assert client.post(url+"/answer",params=params,json=card).is_success
    assert client.post(url+"/answer",params=params,json=card).json()["duplicate"]
    assert client.post(url+"/answer",params=params,json=dict(card,submission_id="again")).status_code == 400
    assert read()["due"] == read()["wrong"] == 0
    second = base+"/"+client.post(base,params=params,json=data).json()["id"]
    other_word = client.get(second,params=params).json()["words"][0]
    assert client.post(second+"/answer",params=params,json=dict(answer,entry=other_word["id"],submission_id="second")).is_success
    shared, = client.get("/api/vocab",params=params).json()
    assert len(shared["sources"]) == 2 and shared["interval_days"] > 0
    update = dict(data,revision=1,words=[{"word":"apple","meaning":"fruit"}])
    assert client.put(url,params=params,json=update).is_success
    assert client.put(url,params=params,json=update).status_code == 400
    assert read()["total"] == read()["learned"] == 1
    assert "fruit" in client.get(url+"/export",params=params).text
    assert client.patch(url,params=params,json={"trashed":True}).is_success
    assert client.post(url+"/answer",params=params,json=answer).status_code == 400
    client = TestClient(create_app(settings))
    assert read()["trashed"]
    assert client.patch(url,params=params,json={"trashed":False}).is_success
    assert read()["today"] == 1 and not read()["trashed"]
