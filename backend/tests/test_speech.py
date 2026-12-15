"""语音缓存并发、口音与本机模型回归。"""

import asyncio
import threading
import wave
from pathlib import Path

import pytest

from app.services.asr_service import OfflineASRService
from app.services.custom_pack_service import _split_sentences
from app.services.tts_cache_service import TTSCacheService, sanitize_english_tts_text


def test_cjk_stripping_and_pure_chinese_silent_fallback(tmp_path, monkeypatch):
    assert sanitize_english_tts_text("种树能给城市降温吗？全球研究给出答案") == ""
    assert sanitize_english_tts_text("难度：四级单词：732读后感：15") == ""
    assert (
        sanitize_english_tts_text("Can Urban Trees (城市树木) Cool Cities? 种树能降温吗？")
        == "Can Urban Trees Cool Cities?"
    )
    assert (
        sanitize_english_tts_text("Cities are 1–3°C hotter.")
        == "Cities are 1 to 3 degrees Celsius hotter."
    )

    service = TTSCacheService(tmp_path)
    calls = []

    def fake_kokoro(text, path, accent):
        calls.append(text)
        path.write_bytes(b"english-wav")
        return True

    monkeypatch.setattr(service, "_synthesize_kokoro_wav", fake_kokoro)

    silent_path, mime = asyncio.run(service.get_or_synthesize("种树能给城市降温吗？", "us"))
    assert mime == "audio/wav"
    assert silent_path.name == "_silent_120ms.wav"
    assert calls == []

    mixed_path, _ = asyncio.run(
        service.get_or_synthesize("A Global Study (全球研究) Weighs In", "us")
    )
    assert mixed_path.read_bytes() == b"english-wav"
    assert calls == ["A Global Study Weighs In"]


def test_split_glued_sentences():
    parts = _split_sentences("Radiate it slowly.Some cities are 7°C hotter.This effect is urban.")
    assert parts == [
        "Radiate it slowly.",
        "Some cities are 7°C hotter.",
        "This effect is urban.",
    ]


def test_fast_engine_prioritizes_piper(tmp_path, monkeypatch):
    service = TTSCacheService(tmp_path)
    order = []

    def fake_kokoro(text, path, accent):
        order.append("kokoro")
        path.write_bytes(b"kokoro")
        return True

    def fake_piper(text, path, accent="us"):
        order.append("piper")
        path.write_bytes(b"piper")
        return True

    monkeypatch.setattr(service, "_synthesize_kokoro_wav", fake_kokoro)
    monkeypatch.setattr(service, "synthesize_offline_wav", fake_piper)

    p_fast, _ = asyncio.run(service.get_or_synthesize("Hello fast mode", "us", engine="fast"))
    p_auto, _ = asyncio.run(service.get_or_synthesize("Hello fast mode", "us", engine="auto"))
    assert p_fast != p_auto
    assert p_fast.read_bytes() == b"piper"
    assert p_auto.read_bytes() == b"kokoro"
    assert order == ["piper", "kokoro"]


def test_concurrent_speech_cache(tmp_path, monkeypatch):
    service = TTSCacheService(tmp_path)
    calls = []
    main_thread = threading.get_ident()

    def synthesize(text, path, accent):
        assert threading.get_ident() != main_thread
        calls.append((text, accent))
        path.write_bytes(accent.encode())
        return True

    monkeypatch.setattr(service, "_synthesize_kokoro_wav", synthesize)

    async def request():
        return await asyncio.gather(
            service.get_or_synthesize("Hello  world", "uk"),
            service.get_or_synthesize(" Hello world ", "uk"),
            service.get_or_synthesize("Hello world", "us"),
        )

    first, duplicate, other = asyncio.run(request())
    assert first == duplicate and first != other
    assert calls == [("Hello world", "uk"), ("Hello world", "us")]


def test_kokoro_and_missing_word_fallback(tmp_path):
    models = Path(__file__).resolve().parents[2] / "data" / "models"
    if not (models / "tts-kokoro").exists():
        pytest.skip("未部署 Kokoro 模型")
    service = TTSCacheService(tmp_path, models)
    asr = OfflineASRService(models)
    sentence = "My mother is an English teacher."
    missing = "The students are learning English at school."
    voices = []
    for accent in ("us", "uk"):
        path, mime = asyncio.run(service.get_or_synthesize(sentence, accent))
        assert mime == "audio/wav"
        with wave.open(str(path)) as audio:
            assert audio.getframerate() == 24000
        voices.append(path.read_bytes())
        assert asr.transcribe_segments(path) == [sentence]
        fallback, _ = asyncio.run(service.get_or_synthesize(missing, accent))
        assert "students" in " ".join(asr.transcribe_segments(fallback)).lower().split()
    assert voices[0] != voices[1]
