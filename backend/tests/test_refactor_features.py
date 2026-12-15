"""P0→P2 重构新增能力的回归测试。

覆盖：
1. 熟词标记 / 熟悉度集合 / 到期队列熟词屏蔽。
2. 跨模块错词回流 FSRS（听写/口语/阅读/写作错词一键入队）。
3. FSRS 目标保留率与每日复习上限配置。
4. 写作草稿与历史版本 SQLite 持久化。
5. 电子书 .txt/.md 分章解析与选章建课。
6. 网页家长端完整备份包下载。
"""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.services.custom_pack_service import parse_bilingual_lines
from app.services.ebook_import_service import parse_ebook_file, parse_text_chapters
from test_acceptance import make_test_settings


def test_bilingual_article_pairing_and_passage_quiz(tmp_path: Path) -> None:
    """验证双语外刊粘贴智能对齐译文、过滤网页杂讯，以及 spaCy+ECDICT 双模式完形/语法填空出题。"""
    raw = (
        "Can Urban Trees Cool Cities? A Global Study Weighs In\n"
        "种树能给城市降温吗？全球研究给出答案。\n"
        "难度：四级单词：732读后感：15\n"
        "Cities are usually hotter than countryside, because asphalt absorbs sunlight slowly.Some cities reach higher temperatures.\n"
        "城市通常比乡村更热，因为沥青缓慢吸收阳光。一些城市达到更高的温度。\n"
    )
    lines = parse_bilingual_lines(raw)
    assert len(lines) == 4
    assert lines[0]["text"] == "Can Urban Trees Cool Cities?"
    assert "降温" in lines[0]["translation"]
    assert lines[1]["text"] == "A Global Study Weighs In"
    assert "全球研究" in lines[1]["translation"]
    assert all("读后感" not in row["text"] and "读后感" not in row["translation"] for row in lines)
    assert lines[2]["text"].startswith("Cities are usually hotter")
    assert lines[3]["text"] == "Some cities reach higher temperatures."
    assert "更高的温度" in lines[3]["translation"]

    client = TestClient(create_app(make_test_settings(tmp_path)))
    sentences_payload = [
        {"id": "s1", "text": "Urban trees significantly reduce summer heat because dense canopies block sunlight."},
        {"id": "s2", "text": "Researchers observed distinct cooling patterns across coastal cities during July."},
    ]
    vocab_quiz = client.post("/api/quiz/passage", json={"mode": "vocab", "sentences": sentences_payload})
    assert vocab_quiz.status_code == 200
    vq = vocab_quiz.json()["questions"]
    assert len(vq) == 2 and vq[0] is not None
    assert vq[0]["answer"] in vq[0]["options"]
    assert "____" in vq[0]["prompt"]

    grammar_quiz = client.post("/api/quiz/passage", json={"mode": "grammar", "sentences": sentences_payload})
    assert grammar_quiz.status_code == 200
    gq = grammar_quiz.json()["questions"]
    assert len(gq) == 2 and gq[0] is not None and gq[1] is not None
    assert gq[0]["answer"].lower() == "because"
    assert gq[1]["answer"].lower() in {"across", "during"}


def test_known_words_familiarity_and_due_masking(tmp_path: Path) -> None:
    """验证熟词标记、熟悉度集合与到期队列熟词屏蔽。"""
    client = TestClient(create_app(make_test_settings(tmp_path)))

    # 收藏一词后应出现在 learning 集合中
    client.post("/api/vocab", json={
        "profile_id": "cet4-demo", "word": "balance", "phonetic": "", "meaning": "平衡",
        "lesson_id": "cet4-campus-01", "item_id": "cet4-p1", "source_sentence": "Balance it.",
    })
    fam = client.get("/api/vocab/familiarity", params={"profile_id": "cet4-demo"}).json()
    assert "balance" in fam["learning"]
    assert fam["known"] == []

    # 标记为熟词后进入 known 集合，且到期队列不再返回
    client.post("/api/vocab/known", json={"profile_id": "cet4-demo", "word": "balance", "known": True})
    fam = client.get("/api/vocab/familiarity", params={"profile_id": "cet4-demo"}).json()
    assert "balance" in fam["known"]
    due = client.get("/api/vocab", params={"profile_id": "cet4-demo", "due_only": "true"}).json()
    assert all(c["normalized_word"] != "balance" for c in due)

    # 取消熟词标记后恢复
    client.post("/api/vocab/known", json={"profile_id": "cet4-demo", "word": "balance", "known": False})
    fam = client.get("/api/vocab/familiarity", params={"profile_id": "cet4-demo"}).json()
    assert "balance" not in fam["known"]


def test_missed_words_collection(tmp_path: Path) -> None:
    """验证错词回流 FSRS：听写/口语错词可批量入队并自动补释义。"""
    client = TestClient(create_app(make_test_settings(tmp_path)))

    res = client.post("/api/vocab/missed", json={
        "profile_id": "cet4-demo",
        "lesson_id": "dictation",
        "items": [
            {"word": "resilient", "source_sentence": "She is resilient."},
            {"word": "coherent", "source_sentence": "Write a coherent essay."},
        ],
    })
    assert res.status_code == 200
    assert res.json()["collected"] == 2

    cards = client.get("/api/vocab", params={"profile_id": "cet4-demo"}).json()
    assert {c["normalized_word"] for c in cards} >= {"resilient", "coherent"}
    # 无释义时由离线词典自动补齐（若词典未命中则使用占位说明）
    for c in cards:
        assert c["sources"][0]["meaning"]


def test_fsrs_prefs_configuration(tmp_path: Path) -> None:
    """验证 FSRS 目标保留率与每日复习上限配置及越界校验。"""
    client = TestClient(create_app(make_test_settings(tmp_path)))

    prefs = client.get("/api/vocab/fsrs-prefs", params={"profile_id": "cet4-demo"}).json()
    assert prefs["desired_retention"] == 0.90
    assert prefs["daily_review_limit"] == 100

    ok = client.put("/api/vocab/fsrs-prefs", json={
        "profile_id": "cet4-demo", "desired_retention": 0.85, "daily_review_limit": 30,
    })
    assert ok.status_code == 200
    assert ok.json()["desired_retention"] == 0.85
    assert ok.json()["daily_review_limit"] == 30

    assert client.put("/api/vocab/fsrs-prefs", json={
        "profile_id": "cet4-demo", "desired_retention": 0.99, "daily_review_limit": 30,
    }).status_code == 422


def test_writing_draft_and_versions_persistence(tmp_path: Path) -> None:
    """验证作文草稿与历史版本持久化到 SQLite 并跨实例保留。"""
    settings = make_test_settings(tmp_path)
    client = TestClient(create_app(settings))

    prompt = "cet4-essay-01"
    assert client.put("/api/writing/draft", json={
        "profile_id": "cet4-demo", "prompt_id": prompt, "essay_text": "My first draft.",
    }).status_code == 200

    assert client.post("/api/writing/versions", json={
        "profile_id": "cet4-demo", "prompt_id": prompt, "essay_text": "Version one.",
        "word_count": 2, "issue_count": 1,
    }).status_code == 200

    draft = client.get("/api/writing/draft", params={"profile_id": "cet4-demo", "prompt_id": prompt}).json()
    assert draft["essay_text"] == "My first draft."
    versions = client.get("/api/writing/versions", params={"profile_id": "cet4-demo", "prompt_id": prompt}).json()
    assert len(versions) == 1 and versions[0]["text"] == "Version one."

    # 重启后仍在（SQLite 持久化）
    restarted = TestClient(create_app(settings))
    assert restarted.get("/api/writing/draft", params={"profile_id": "cet4-demo", "prompt_id": prompt}).json()["essay_text"] == "My first draft."


def test_ebook_txt_md_parsing_and_chapter_import(tmp_path: Path) -> None:
    """验证 .txt/.md 分章解析与选章建课。"""
    client = TestClient(create_app(make_test_settings(tmp_path)))

    md_text = "# Chapter 1\nConsistent practice improves retention.\n\n## Chapter 2\nListening carefully reveals natural rhythm.\n"
    chapters = parse_ebook_file("sample.md", md_text.encode("utf-8"))
    assert len(chapters) == 2
    assert chapters[0]["title"].startswith("Chapter 1")

    # 预览接口
    preview = client.post("/api/custom-packs/ebook/preview",
                          data={"profile_id": "cet4-demo"},
                          files={"file": ("sample.md", md_text, "text/markdown")})
    assert preview.status_code == 200
    assert len(preview.json()["chapters"]) == 2

    # 选章导入建课
    imported = client.post("/api/custom-packs/ebook/import",
                           data={"profile_id": "cet4-demo", "title": "My Book Ch1", "stage": "cet4", "chapter_index": 1},
                           files={"file": ("sample.md", md_text, "text/markdown")})
    assert imported.status_code == 200
    assert imported.json()["lesson_id"].startswith("custom-text-")


def test_web_backup_download(tmp_path: Path) -> None:
    """验证网页家长端完整备份包下载返回合法 ZIP 且含 manifest。"""
    client = TestClient(create_app(make_test_settings(tmp_path)))

    resp = client.get("/api/admin/backup")
    assert resp.status_code == 200
    assert "application/zip" in resp.headers["content-type"]
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        assert "db/english_study.db" in names
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert "db/english_study.db" in manifest["files"]

    # 轻量备份仅含个人数据（不含内置静态课包），且缓存统计与清理接口正常
    light = client.get("/api/admin/backup", params={"mode": "light"})
    assert light.status_code == 200
    with zipfile.ZipFile(io.BytesIO(light.content)) as zf:
        names = zf.namelist()
        assert "db/english_study.db" in names
        assert not any(n.startswith("packs/cet4-") for n in names)

    st = client.get("/api/admin/cache-stats")
    assert st.status_code == 200 and "file_count" in st.json()
    cl = client.post("/api/admin/cache-clear")
    assert cl.status_code == 200 and "deleted_files" in cl.json()


def test_exam_expansion_script_generation_and_import(tmp_path: Path) -> None:
    """验证四六级/雅思/托福扩容脚本幂等生成且可被 LessonService 正常导入。"""
    import importlib.util

    script_path = Path(__file__).resolve().parents[2] / "scripts" / "build_exam_expansion.py"
    spec = importlib.util.spec_from_file_location("build_exam_expansion", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    settings = make_test_settings(tmp_path)
    first = mod.write_exam_expansion_packs(settings.packs_dir)
    assert first["written"] == 16 and first["skipped"] == 0
    second = mod.write_exam_expansion_packs(settings.packs_dir)
    assert second["written"] == 0 and second["skipped"] == 16

    client = TestClient(create_app(settings))
    lessons = client.get("/api/lessons", params={"profile_id": "cet4-demo"}).json()
    ids = {row["id"] for row in lessons}
    assert {"cet4-grammar-07", "cet6-read-04", "ielts-listen-04", "toefl-grammar-08"} <= ids
