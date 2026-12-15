"""本地纯离线口语跟读语音识别（faster-whisper）与词级漏读/错读比对评测服务。

隐私与架构原则：
1. 100% 在本机 CPU 通过 CTranslate2 运行 faster-whisper tiny.en 模型，儿童与成人录音绝不上传任何外部服务器；
2. 利用内置 PyAV 直接解码浏览器录制的 audio/webm、audio/mp4、audio/wav，无需额外安装系统级 ffmpeg.exe；
3. 输出识别文本、整体词级匹配度百分比以及每个目标单词的状态（ok / missed / wrong / extra）。
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import Any


def _tokenize_clean(text: str) -> list[tuple[str, str]]:
    """保留原词展示形态的同时提取小写纯字母数字词元用于对齐。"""
    result: list[tuple[str, str]] = []
    for raw in text.replace("’", "'").strip().split():
        norm = re.sub(r"[^a-zA-Z0-9']", "", raw).lower().strip("'")
        if norm:
            result.append((raw, norm))
    return result


def align_transcript(expected_text: str, transcript: str) -> dict[str, Any]:
    """将期望目标句与识别转写文本进行词级对齐并计算匹配得分。"""
    exp_tokens = _tokenize_clean(expected_text)
    spk_tokens = _tokenize_clean(transcript)
    if not exp_tokens:
        return {
            "expected_text": expected_text,
            "transcript": transcript.strip(),
            "accuracy_percent": 0,
            "words": [],
            "feedback": "未提供目标比对文本。",
        }

    exp_norms = [n for _, n in exp_tokens]
    spk_norms = [n for _, n in spk_tokens]
    matcher = difflib.SequenceMatcher(a=exp_norms, b=spk_norms, autojunk=False)

    words_out: list[dict[str, str]] = []
    matched_count = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for idx in range(i1, i2):
                matched_count += 1
                words_out.append(
                    {"expected": exp_tokens[idx][0], "spoken": spk_tokens[j1 + idx - i1][0], "status": "ok"}
                )
        else:
            # 替换片段可能长短不一。逐对比较后，把尾部独立标为漏词或多词。
            for offset in range(max(i2 - i1, j2 - j1)):
                expected = exp_tokens[i1 + offset][0] if i1 + offset < i2 else ""
                spoken = spk_tokens[j1 + offset][0] if j1 + offset < j2 else ""
                status = "extra" if not expected else ("missed" if not spoken else "wrong")
                words_out.append({"expected": expected, "spoken": spoken, "status": status})

    accuracy = round(matched_count / len(words_out) * 100)
    if accuracy == 100:
        feedback = "识别文本与目标句一致。可回听录音，对比重音与节奏。"
    elif accuracy >= 65:
        feedback = "识别结果与原句有差异，请回听标记处，核对漏词、替换或多读。"
    else:
        feedback = "识别结果与原句差异较大。可以降低播放速度，分句跟读，或检查录音是否清晰。"

    return {
        "expected_text": expected_text,
        "transcript": transcript.strip(),
        "accuracy_percent": accuracy,
        "words": words_out,
        "feedback": feedback,
    }


def _decode_audio_16k(audio_path: Path) -> Any:
    """使用内置 PyAV 将任意浏览器音频（webm/mp4/ogg/wav）解码重采样为 16kHz 单声道 float32 数组。"""
    import av
    import numpy as np

    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks: list[Any] = []
    with av.open(str(audio_path), mode="r") as container:
        for frame in container.decode(audio=0):
            frame.pts = None
            for resampled in resampler.resample(frame):
                chunks.append(resampled.to_ndarray()[0])
        for resampled in resampler.resample(None):
            chunks.append(resampled.to_ndarray()[0])
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32)


class OfflineASRService:
    """基于 faster-whisper 的本地离线口语识别评测服务。"""

    def __init__(self, models_dir: Path) -> None:
        self.models_dir = models_dir
        self._model: Any = None

    def _resolve_model_dir(self) -> Path | None:
        """定位本地已下载的 faster-whisper 模型目录。"""
        candidate = self.models_dir / "asr" / "faster-whisper-tiny.en"
        if (candidate / "model.bin").is_file():
            return candidate
        return None

    def is_available(self) -> bool:
        """检查离线 ASR 模型文件是否已就绪。"""
        return self._resolve_model_dir() is not None

    def _get_model(self) -> Any:
        """懒加载 faster-whisper CPU int8 推理实例。"""
        if self._model is not None:
            return self._model
        model_dir = self._resolve_model_dir()
        if model_dir is None:
            raise RuntimeError(
                "本地离线语音识别模型未安装，请执行 python scripts/download_offline_models.py"
            )
        from faster_whisper import WhisperModel

        self._model = WhisperModel(str(model_dir), device="cpu", compute_type="int8")
        return self._model

    def transcribe_segments(self, audio_path: Path) -> list[str]:
        """离线转写整段音频并按自然断句切分为干净的英文句子列表（用于无字幕音频一键建课）。"""
        return [str(row["text"]) for row in self.transcribe_timed_segments(audio_path)]

    def transcribe_timed_segments(self, audio_path: Path) -> list[dict[str, Any]]:
        """保留 Whisper 映射到原始音轨的起止时间，用于无字幕精听。"""
        model = self._get_model()
        waveform = _decode_audio_16k(audio_path)
        if waveform.size == 0:
            return []
        segments, _ = model.transcribe(
            waveform,
            language="en",
            beam_size=2,
            vad_filter=True,
        )
        lines: list[dict[str, Any]] = []
        for seg in segments:
            cleaned = " ".join(seg.text.strip().split())
            if cleaned:
                start = max(0, round(seg.start * 1000))
                lines.append({"text": cleaned, "start_ms": start, "end_ms": max(start + 1, round(seg.end * 1000))})
        return lines

    def evaluate_audio_file(self, audio_path: Path, expected_text: str) -> dict[str, Any]:
        """对本地录音文件执行离线英文转写并与目标句进行词级对齐评测。

        开启 faster-whisper 词级时间戳与置信度，额外输出发音含糊词、卡顿停顿
        与语速诊断，用于精听逐词定位（对标 Echo-Loop / Enjoy App）。
        """
        model = self._get_model()
        waveform = _decode_audio_16k(audio_path)
        if waveform.size == 0:
            result = align_transcript(expected_text, "")
            result["engine"] = "faster-whisper-tiny.en (local-cpu)"
            result["avg_confidence"] = None
            result["low_confidence_words"] = []
            result["hesitations"] = []
            result["speech_rate_wpm"] = None
            return result

        segments, _ = model.transcribe(
            waveform,
            language="en",
            beam_size=2,
            vad_filter=True,
            word_timestamps=True,
        )
        transcript_parts: list[str] = []
        word_tokens: list[dict[str, Any]] = []
        for seg in segments:
            transcript_parts.append(seg.text.strip())
            for w in getattr(seg, "words", None) or []:
                word_tokens.append(
                    {
                        "word": str(w.word).strip(),
                        "probability": round(float(w.probability), 3),
                        "start": round(float(w.start), 2),
                        "end": round(float(w.end), 2),
                    }
                )
        transcript = " ".join(p for p in transcript_parts if p).strip()
        result = align_transcript(expected_text, transcript)
        result["engine"] = "faster-whisper-tiny.en (local-cpu)"

        if word_tokens:
            probs = [w["probability"] for w in word_tokens]
            result["avg_confidence"] = round(sum(probs) / len(probs), 3)
            # 置信度低于 0.5 的词通常为吞音/含混/杂音，标记为「含糊词」。
            result["low_confidence_words"] = [w for w in word_tokens if w["probability"] < 0.5]
            # 词间停顿超过 0.7 秒视为明显卡顿。
            result["hesitations"] = [
                round(w2["start"] - w1["end"], 2)
                for w1, w2 in zip(word_tokens, word_tokens[1:])
                if w2["start"] - w1["end"] > 0.7
            ]
            if len(word_tokens) > 1:
                span = max(0.001, word_tokens[-1]["end"] - word_tokens[0]["start"])
                result["speech_rate_wpm"] = round(len(word_tokens) / (span / 60), 1)
            else:
                result["speech_rate_wpm"] = None
        else:
            result["avg_confidence"] = None
            result["low_confidence_words"] = []
            result["hesitations"] = []
            result["speech_rate_wpm"] = None
        return result
