"""音频切片与编码辅助工具（基于内置 PyAV + 标准库 wave，零外部命令行依赖）。

用于为「真原声跟读波形 AB 对比」按 [start_ms, end_ms] 截取课包原声片段，
解码重采样为 16kHz 单声道 WAV 返回，供前端 Web Audio API 直接消费。
"""

from __future__ import annotations

import wave
from io import BytesIO
from pathlib import Path

MAX_SEGMENT_MS = 120_000


def slice_audio_segment(audio_path: Path, start_ms: int, end_ms: int) -> tuple[bytes, str]:
    """截取音频文件的 [start_ms, end_ms] 片段并编码为 16kHz 单声道 WAV 字节流。"""
    from app.services.asr_service import _decode_audio_16k

    try:
        start = max(0, int(start_ms))
        end = max(start + 80, int(end_ms))
    except (TypeError, ValueError) as exc:
        raise ValueError("start_ms / end_ms 必须为整数毫秒。") from exc

    if end - start > MAX_SEGMENT_MS:
        raise ValueError("截取片段不能超过 120 秒。")

    samples = _decode_audio_16k(audio_path)
    if samples.size == 0:
        raise ValueError("音频文件无可解码音轨。")

    sample_rate = 16_000
    i0 = min(samples.size, int(start / 1000 * sample_rate))
    i1 = min(samples.size, int(end / 1000 * sample_rate))
    segment = samples[i0:i1]
    if segment.size < sample_rate // 20:
        raise ValueError("截取片段过短，请检查时间轴。")

    peak = float(abs(segment).max()) or 1.0
    pcm = (segment / peak * 0.95 * 32767).astype("int16")
    buf = BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return buf.getvalue(), "audio/wav"
