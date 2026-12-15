"""英语长难句词法/句法精析与个人长难句收藏库自动化测试。"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from tests.test_acceptance import REPO_ROOT, make_test_settings


@pytest.mark.skipif(not (REPO_ROOT / "data/models/spacy").exists(), reason="Requires the local spaCy model")
def test_syntax_analyzer_and_saved_sentences_isolation(tmp_path: Path) -> None:
    """验证定语从句/多层复合句拆解、主干提取、结构树生成及长难句收藏库档案隔离。"""
    settings = replace(make_test_settings(tmp_path), root_dir=REPO_ROOT)
    client = TestClient(create_app(settings))

    health = client.get("/api/health").json()
    assert health["syntax_ready"] is True

    text = (
        "The young man who is reading a book in the library is my brother. "
        "While digital dictionaries offer instant definitions, studies conducted across universities show that learners retain words longer."
    )
    resp = client.post("/api/syntax/analyze", json={"text": text})
    assert resp.status_code == 200
    body = resp.json()
    assert body["sentence_count"] == 2

    s1 = body["sentences"][0]
    assert s1["pattern_code"] == "SVC"
    assert s1["layers"]["stripped_modifiers"] == "The young man is my brother."
    assert s1["layers"]["core_skeleton"] == "The man is my brother."
    assert any(c["role"] == "rel_clause" for c in s1["chunks"])
    assert any(cl["kind"] == "定语从句" and cl["connector"] == "who" for cl in s1["clauses"])
    assert s1["tree"]["label"] == "完整句子" and len(s1["tree"]["children"]) >= 3
    assert any(t["word"] == "library" and t["meaning"] for t in s1["tokens"])

    s2 = body["sentences"][1]
    assert s2["pattern_code"] == "SVO"
    assert any(c["role"] == "adv_clause" for c in s2["chunks"])
    assert any(c["role"] == "nonfinite" for c in s2["chunks"])
    assert any(c["role"] == "noun_clause" for c in s2["chunks"])

    # 验证长难句收藏与档案严格隔离
    saved = client.post(
        "/api/syntax/saved",
        json={
            "profile_id": "cet4-demo",
            "sentence_text": s1["text"],
            "pattern_name": s1["pattern_name"],
            "skeleton_text": s1["layers"]["core_skeleton"],
            "source_title": "CET-4 Reading",
        },
    )
    assert saved.status_code == 200
    saved_id = saved.json()["id"]

    adult_list = client.get("/api/syntax/saved", params={"profile_id": "cet4-demo"}).json()
    kids_list = client.get("/api/syntax/saved", params={"profile_id": "kids-demo"}).json()
    assert len(adult_list) == 1 and adult_list[0]["id"] == saved_id
    assert kids_list == []

    # 跨档案删除必须失败（404），本档案删除成功
    assert client.delete(f"/api/syntax/saved/{saved_id}", params={"profile_id": "kids-demo"}).status_code == 404
    assert client.delete(f"/api/syntax/saved/{saved_id}", params={"profile_id": "cet4-demo"}).status_code == 200
    assert client.get("/api/syntax/saved", params={"profile_id": "cet4-demo"}).json() == []
