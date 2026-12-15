"""自定义词书的本地导入、去重、补全与 TSV 导出，不写入学习数据。"""
from __future__ import annotations

import csv
import json
import re
import zipfile
from collections.abc import Iterable, Iterator
from html import unescape
from io import BytesIO, StringIO
from pathlib import Path

from app.services.dictionary_service import DictionaryService
from app.services.vocab_service import normalize_word
from app.services.word_atlas_service import WordAtlasService

_LIMITS = {"word": 150, "phonetic": 200, "meaning": 2000, "example": 600}
_ALIASES = {
    "word": ("word", "english", "term", "front", "单词", "英文", "英语", "词汇", "词条", "英文单词", "正面"),
    "phonetic": ("phonetic", "phonetics", "ipa", "pronunciation", "音标", "发音"),
    "meaning": ("meaning", "translation", "definition", "back", "chinese", "释义", "中文", "中文释义", "翻译", "解释", "背面"),
    "example": ("example", "sentence", "context", "source_sentence", "例句", "英文例句", "语境"),
}
_FIELDS = {name: field for field, names in _ALIASES.items() for name in names}
_FORMULA = re.compile(r"^[=+\-@＝＋－＠]")


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    if b"\0" in data:
        raise ValueError("无法读取此文本，请另存为 UTF-8。")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("gb18030")


def _excel(data: bytes, suffix: str) -> Iterator[list]:
    try:
        if suffix == ".xls":
            import xlrd
            if not data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
                raise ValueError
            book = xlrd.open_workbook(file_contents=data, on_demand=True)
            try:
                sheet = book.sheet_by_index(0)
                for i in range(sheet.nrows):
                    yield sheet.row_values(i, 0, 64)
            finally:
                book.release_resources()
        else:
            import openpyxl
            with zipfile.ZipFile(BytesIO(data)) as z:
                if len(z.filelist) > 2000 or sum(f.file_size for f in z.filelist) > 64 * 1024**2:
                    raise ValueError
            book = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
            try:
                sheet = book.worksheets[0]
                sheet.reset_dimensions()
                for i, row in enumerate(sheet.iter_rows(max_col=64, values_only=True)):
                    if i >= 100_000:
                        raise ValueError
                    values = list(row)
                    while values and values[-1] is None:
                        values.pop()
                    yield values
            finally:
                book.close()
    except ImportError as exc:
        raise ValueError("缺少 Excel 读取组件，请更新后端依赖或另存为 CSV。") from exc
    except Exception as exc:
        raise ValueError("无法读取 Excel，请检查文件格式、文件大小及加密状态，或将首张工作表另存为 CSV。") from exc


def _json_entries(text: str) -> Iterator[dict]:
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("words")
    if not isinstance(data, list):
        raise ValueError("JSON 需为单词数组，或包含 words 数组的对象。")
    for row in data:
        if isinstance(row, str):
            yield {"word": row}
        elif isinstance(row, dict):
            entry = {_FIELDS[k.strip().lower()]: v for k, v in row.items() if k.strip().lower() in _FIELDS}
            if not entry.get("meaning") and isinstance(row.get("translations"), list):
                entry["meaning"] = "；".join(
                    t["translation"] for t in row["translations"]
                    if isinstance(t, dict) and isinstance(t.get("translation"), str)
                )
            yield entry
        else:
            yield {}


def _columns(rows: Iterable[list], html: bool = False) -> Iterator[dict]:
    fields = None
    first = True
    for row in rows:
        values = [str(v).strip() if v is not None else "" for v in row]
        if not any(values) or values[0].startswith("#"):
            continue
        if html:
            values = [unescape(re.sub(r"<[^>]+>", " ", v)) for v in values]
        if first:
            first = False
            header = [_FIELDS.get(v.lower()) for v in values]
            if "word" in header and (len(header) == 1 or sum(bool(k) for k in header) >= 2):
                fields = header
                continue
        if fields:
            yield {k: v for k, v in zip(fields, values) if k}
        elif len(values) == 2:
            yield {"word": values[0], "meaning": values[1]}
        else:
            yield dict(zip(_LIMITS, values))


def _entries(data: bytes, suffix: str) -> Iterator[dict]:
    if suffix in {".xls", ".xlsx"}:
        yield from _columns(_excel(data, suffix))
        return
    if suffix not in {"", ".txt", ".csv", ".tsv", ".json"}:
        raise ValueError("请选择 TXT、CSV、TSV、JSON、XLS 或 XLSX 文件。")
    try:
        text = _decode(data)
        if suffix == ".json":
            yield from _json_entries(text)
            return
        sep = "\t" if suffix == ".tsv" or (suffix != ".csv" and "\t" in text) else ","
        # Anki 前导信息不属于数据行，列顺序以导出的 #columns 为准。
        header, html = "", False
        source = StringIO(text, newline="")
        while True:
            offset = source.tell()
            line = source.readline()
            if not line.startswith("#"):
                source.seek(offset)
                break
            key, _, value = line.strip().partition(":")
            if key.lower() == "#separator":
                sep = {"tab": "\t", "comma": ",", "semicolon": ";", "pipe": "|"}.get(value.lower(), sep)
            if key.lower() == "#columns":
                header = value
            if key.lower() == "#html":
                html = value.lower() == "true"
        if header and any(_FIELDS.get(v.strip().lower()) == "word" for v in header.split(sep)):
            source = StringIO(header + "\n" + source.read(), newline="")
        yield from _columns(csv.reader(source, delimiter=sep, strict=True), html)
    except UnicodeError as exc:
        raise ValueError("无法识别文本编码，请另存为 UTF-8。") from exc
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("无法解析 JSON，请检查单词数组格式。") from exc
    except csv.Error as exc:
        raise ValueError("无法解析词表，请检查引号和分隔符。") from exc


def _complete(entry: dict, hit: dict, atlas: WordAtlasService) -> None:
    word = entry["word"]
    note = atlas.entries.get(word.casefold(), {})
    example = next((s["en"] for s in note.get("ex", []) if s.get("en")), "")
    entry["phonetic"] = entry["phonetic"] or (hit.get("phonetic") or note.get("us") or note.get("uk") or "")[:200]
    entry["meaning"] = entry["meaning"] or (hit.get("meaning") or "；".join(
        s["zh"] for s in note.get("senses", []) if s.get("zh")
    ))[:2000]
    entry["example"] = entry["example"] or (example or hit.get("example") or "")[:600]


def parse_words(data: bytes, filename: str, dictionary: DictionaryService, atlas: WordAtlasService) -> dict:
    """按首次出现顺序合并重复行，先保留用户字段，再用本地词典补空。"""
    if len(data) > 10 * 1024**2:
        raise ValueError("文件不能超过 10 MB。")
    unique: dict[str, dict[str, str]] = {}
    skipped = duplicates = 0
    for number, row in enumerate(_entries(data, Path(filename).suffix.lower()), start=1):
        if number > 100_000:
            raise ValueError("原始行数过多，请清理重复数据并拆分文件。")
        entry = {}
        for key, limit in _LIMITS.items():
            value = row.get(key)
            value = " ".join(value.split()) if isinstance(value, str) else ""
            if value.startswith("'") and _FORMULA.match(value[1:]):
                value = value[1:]
            if len(value) > limit or re.search(r"[\x00-\x1f\ud800-\udfff]", value):
                raise ValueError(f"第 {number} 条数据的 {key} 字段含无效字符或超过 {limit} 字符。")
            entry[key] = value
        word = entry["word"]
        if not re.search("[a-zA-Z]", word) or _FORMULA.match(word):
            skipped += 1
            continue
        norm = normalize_word(word)
        if norm in unique:
            duplicates += 1
            for key, value in entry.items():
                if not unique[norm][key]:
                    unique[norm][key] = value
        else:
            unique[norm] = entry
            if len(unique) > 10_000:
                raise ValueError("每次最多导入 10,000 个单词，请拆分文件。")
    if not unique:
        raise ValueError("未找到有效英文单词，请检查单词列或每行填写一个英文单词。")
    words = list(unique.values())
    hits = dictionary.lookup_many([entry["word"] for entry in words if not all(entry.values())])
    for entry in words:
        _complete(entry, hits.get(entry["word"], {}), atlas)
    return {"words": words, "duplicates": duplicates, "skipped": skipped,
            "missing": sum(not e["meaning"] for e in words)}


def export_words(words: list[dict]) -> bytes:
    """导出 Excel 友好的 UTF-8 TSV，规避公式解释并仅含词条内容。"""
    def safe(value: str) -> str:
        value = " ".join((value or "").split())
        return "'" + value if _FORMULA.match(value) else value

    stream = StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t")
    writer.writerow(_LIMITS)
    for entry in words:
        writer.writerow([safe(entry.get(key, "")) for key in _LIMITS])
    return stream.getvalue().encode("utf-8-sig")
