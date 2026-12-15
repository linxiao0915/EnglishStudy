"""可交换的教材仅包含正文、翻译、时间轴和原声，不携带档案、进度或内部 ID。"""

from __future__ import annotations

import json
import shutil
import zipfile
import zlib
from pathlib import Path
from typing import Any, BinaryIO

from pydantic import BaseModel, ConfigDict, Field, ValidationError

AUDIO_TYPES = (".mp3", ".wav", ".m4a", ".webm", ".ogg")
_FORMAT = "EnglishStudy/1"
_MAX_JSON = 16 * 1024 * 1024
_MAX_AUDIO = 512 * 1024 * 1024


class _Line(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    text: str = Field(min_length=1)
    translation: str = ""
    start_ms: int | None = Field(default=None, ge=0)
    end_ms: int | None = Field(default=None, ge=1)


class _Document(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    format: str
    title: str = Field(min_length=1, max_length=120)
    stage: str = Field(min_length=1)
    lines: list[_Line] = Field(min_length=1)
    audio: str | None


def _validate(data: bytes) -> _Document:
    if len(data) > _MAX_JSON:
        raise ValueError("教材正文文件不能超过 16 MB。")
    try:
        doc = _Document.model_validate_json(data)
    except ValidationError as exc:
        raise ValueError("教材格式有误，请检查标题、正文、翻译和时间轴。") from exc
    if doc.format != _FORMAT:
        raise ValueError("不支持此版本的教材，请重新导出。")
    if doc.audio is not None and doc.audio not in {"source" + ext for ext in AUDIO_TYPES}:
        raise ValueError("教材原声格式不支持。")
    if not doc.audio and sum(len(line.text) for line in doc.lines) > 150000:
        raise ValueError("正文最多 150,000 字符。")
    for line in doc.lines:
        if line.start_ms is None and line.end_ms is None:
            continue  # 兼容未记录时间轴的旧原声课包
        if not doc.audio or line.start_ms is None or line.end_ms is None or line.start_ms >= line.end_ms:
            raise ValueError("教材时间轴不完整或起止时间有误。")
    return doc


def write_archive(output: Path, root: Path, payload: dict[str, Any]) -> None:
    passage = payload["items"][0]
    audio = None
    if passage.get("audio"):
        audio = (root / passage["audio"]).resolve()
        if not audio.is_relative_to(root.resolve()) or not audio.is_file():
            raise ValueError("未找到教材原声文件。")
        if not 0 < audio.stat().st_size <= _MAX_AUDIO:
            raise ValueError("原声文件为空或超过 512 MB。")
    doc = {
        "format": _FORMAT, "stage": payload["stage"], "title": payload["title"],
        "lines": [{k: line[k] for k in _Line.model_fields if k in line} for line in passage["sentences"]],
        "audio": "source" + audio.suffix.lower() if audio else None,
    }
    data = json.dumps(doc, ensure_ascii=False).encode("utf-8")
    _validate(data)
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("textbook.json", data, compress_type=zipfile.ZIP_DEFLATED)
        if audio:
            archive.write(audio, doc["audio"])


def read_archive(stream: BinaryIO, folder: Path, allowed_stages: list[str]) -> _Document:
    """只将白名单中的单个原声写入临时目录，不使用压缩包提供的路径。"""
    try:
        with zipfile.ZipFile(stream) as archive:
            names = archive.namelist()
            if len(names) not in (1, 2) or "textbook.json" not in names or len(set(names)) != len(names):
                raise ValueError("请选择由「我的教材」导出的教材 ZIP。")
            for info in archive.infolist():
                if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise ValueError("不支持加密或特殊压缩格式。")
            if archive.getinfo("textbook.json").file_size > _MAX_JSON:
                raise ValueError("教材正文文件不能超过 16 MB。")
            doc = _validate(archive.read("textbook.json"))
            if doc.stage not in allowed_stages:
                raise PermissionError("当前档案没有该教材的学段权限。")
            if set(names) != ({"textbook.json", doc.audio} if doc.audio else {"textbook.json"}):
                raise ValueError("压缩包文件与教材清单不一致。")
            if doc.audio:
                info = archive.getinfo(doc.audio)
                if not 0 < info.file_size <= _MAX_AUDIO:
                    raise ValueError("原声文件为空或超过 512 MB。")
                with archive.open(info) as src, (folder / doc.audio).open("xb") as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
                    if dst.tell() != info.file_size:
                        raise ValueError("教材原声文件不完整。")
            return doc
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError) as exc:
        raise ValueError("教材 ZIP 无效或已损坏。") from exc
