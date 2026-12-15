"""离线边界与上传原声保护。"""
import asyncio
import importlib.util
import json
from pathlib import Path

import pytest

from app.services.tts_cache_service import TTSCacheService


def test_no_implicit_network(tmp_path, monkeypatch):
    monkeypatch.delenv("ENGLISH_STUDY_ALLOW_CLOUD_TTS", raising=False)
    service = TTSCacheService(tmp_path)
    with pytest.raises(RuntimeError, match="禁止联网"):
        asyncio.run(service.get_or_synthesize("This stays local."))


def test_preparation_preserves_original(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[2] / "scripts" / "prepare_audio.py"
    spec = importlib.util.spec_from_file_location("prepare_audio", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "detect_http_proxy", lambda: pytest.fail("自动模式不得联网"))
    monkeypatch.setattr(module, "synthesize_windows_sapi", lambda text, path: path.write_text(text))
    for name in ("custom-audio-sample", "built-in"):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "source.wav").write_text("original")
        payload = {"id": name, "items": [{"audio": "source.wav", "tts_text": "generated"}]}
        (folder / "lesson.json").write_text(json.dumps(payload))
    assert module.prepare_all_packs(tmp_path, force=True) == (1, {"sapi": 1})
    assert (tmp_path / "custom-audio-sample/source.wav").read_text() == "original"


def test_practice_content():
    packs = Path(__file__).resolve().parents[2] / "content" / "packs"
    files = list(packs.glob("*-lab-01/lesson.json"))
    assert files
    for f in files:
        pack = json.loads(f.read_text(encoding="utf8"))
        assert pack["id"] == f.parent.name
        for item in pack["items"]:
            questions = item.get("rc_questions", [item])
            for q in questions:
                assert q["correct_option"] in {o["id"] for o in q["options"]}
                if "evidence_sentence_id" in q:
                    assert q["evidence_sentence_id"] in {s["id"] for s in item["sentences"]}
