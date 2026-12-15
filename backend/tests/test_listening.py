"""导入完整性、时间轴与跟读转写回归。"""
import json
from io import BytesIO
from unittest.mock import Mock

import pytest

from app.services.asr_service import align_transcript
from app.services.custom_pack_service import CustomPackService


@pytest.fixture
def factory(tmp_path):
    dictionary = Mock()
    dictionary.lookup.return_value = {}
    return CustomPackService(tmp_path, Mock(), dictionary, Mock())


def test_keep_long_text_and_srt(factory, tmp_path):
    text = " ".join(f"Learn new words every day {i}." for i in range(45))
    result = factory.create_from_text("Reading", "cet4", text, ["cet4"])
    items = json.loads((tmp_path / result["lesson_id"] / "lesson.json").read_text("utf8"))["items"]
    assert result["sentence_count"] == 45
    assert items[0]["tts_text"] == text
    assert items[0]["sentences"][-1]["text"].endswith("44.")

    srt = "\r\n\r\n".join(f"{i+1}\r\n00:00:{i:02d},125 --> 00:00:{i:02d}.850\r\n{i}" for i in range(45))
    result = factory.create_from_audio("Song", "cet4", "a.wav", BytesIO(b"audio"), "\ufeff"+srt, ["cet4"])
    root = tmp_path / result["lesson_id"]
    items = json.loads((root / "lesson.json").read_text("utf8"))["items"]
    assert result["sentence_count"] == 45
    row = items[0]["sentences"][-1]
    assert (row["start_ms"], row["end_ms"], row["text"]) == (44125, 44850, "44")
    assert items[1]["sentences"] == items[0]["sentences"][:1]
    assert (root / items[1]["audio"]).read_bytes() == b"audio"


def test_clean_failed_import_and_keep_whisper_times(factory, tmp_path):
    with pytest.raises(ValueError):
        factory.create_from_audio("Song", "cet4", "a.wav", b"x", "1\nbad timing\nOK", ["cet4"])
    assert not list(tmp_path.iterdir())
    factory.asr_service.transcribe_timed_segments.return_value = [{"text": "Hi", "start_ms": 123, "end_ms": 940}]
    factory.lesson_service.import_pack_file.side_effect = RuntimeError("failed")
    with pytest.raises(RuntimeError):
        factory.create_from_audio("Song", "cet4", "a.wav", b"x", "", ["cet4"])
    assert not list(tmp_path.iterdir())
    factory.lesson_service.import_pack_file.side_effect = None
    result = factory.create_from_audio("Song", "cet4", "a.wav", b"x", "", ["cet4"])
    items = json.loads((tmp_path / result["lesson_id"] / "lesson.json").read_text("utf8"))["items"]
    assert items[0]["sentences"][0]["start_ms"] == 123
    assert items[1]["sentences"][0]["end_ms"] == 940


def test_extra_spoken_tokens():
    result = align_transcript("I am here.", "I am still here.")
    assert result["accuracy_percent"] == 75
    assert result["words"][2] == {"status": "extra", "spoken": "still", "expected": ""}
    result = align_transcript("I like trees.", "I like my garden.")
    assert [w["status"] for w in result["words"]] == ["ok", "ok", "wrong", "extra"]
    assert align_transcript("I like trees.", "I like tree.")["accuracy_percent"] < 100


def test_cli_keeps_timeline_and_original(tmp_path):
    from pathlib import Path
    import subprocess
    import sys

    cli = Path(__file__).resolve().parents[2] / "scripts/import_srt_listening.py"
    srt = tmp_path / "lesson.srt"
    srt.write_text("\n\n".join(
        f"{i+1}\n00:00:{i:02d},200 --> 00:00:{i:02d},980\nThis is line {i}."
        for i in range(45)
    ), encoding="utf8")
    wav = tmp_path / "original.wav"
    wav.write_bytes(b"original")
    for name in ("audio", "silent"):
        cmd = [sys.executable, str(cli), str(srt), "--packs-dir", str(tmp_path),
               "--id", name, "--stage", "cet4", "--title", "Practice"]
        if name == "audio":
            cmd.extend(["--audio", str(wav)])
        subprocess.run(cmd, check=True)
        items = json.loads((tmp_path / name / "lesson.json").read_text(encoding="utf8"))["items"]
        assert len(items[0]["sentences"]) == 45
        assert items[0]["sentences"][-1]["start_ms"] == 44200
        assert items[1]["sentences"][0]["start_ms"] == 200
        if name == "audio":
            assert (tmp_path / name / items[1]["audio"]).read_bytes() == b"original"
        else:
            assert all("audio" not in item for item in items)
