"""网页和命令行导入共用的 SRT 字幕时间轴解析。"""

import re
from typing import Any

_STAMP = r"(\d{1,}):([0-5]\d):([0-5]\d)[,.](\d{1,3})"
_TIMELINE = re.compile(rf"{_STAMP}\s*-->\s*{_STAMP}(?:\s+.*)?")


def _milliseconds(parts: tuple[str, ...]) -> int:
    hours, minutes, seconds, fraction = parts
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(fraction.ljust(3, "0"))


def parse_srt_lines(srt_text: str) -> list[dict[str, Any]]:
    """保留时间轴、短句和数字字幕。拒绝损坏的字幕，避免只导入一部分。"""
    sentences = []
    for index, block in enumerate(re.split(r"\n[ \t]*\n+", srt_text.lstrip("\ufeff").strip().replace("\r\n", "\n")), 1):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines[0].isdigit():
            lines.pop(0)
        match = _TIMELINE.fullmatch(lines[0]) if lines else None
        text = re.sub(r"<[^>]+>", "", " ".join(lines[1:])).strip()
        if not match or not text or "-->" in text:
            raise ValueError(f"第 {index} 条字幕格式错误，请检查时间轴、正文和空行。")
        start = _milliseconds(match.groups()[:4])
        end = _milliseconds(match.groups()[4:])
        if end <= start:
            raise ValueError(f"第 {index} 条字幕结束时间必须晚于起始时间。")
        sentences.append({"text": text, "start_ms": start, "end_ms": end})
    return sentences
