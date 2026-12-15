"""纯离线电子书与长文档（.epub / .md / .txt）分章解析服务（对标 Lute-v3 / KOReader）。

完全使用 Python 标准库（zipfile + xml.etree.ElementTree + html.parser）解析 EPUB OPF Spine 与 XHTML 章节，
零外部云端依赖，并防御 ZIP 路径穿越与超大炸弹文件。
"""

from __future__ import annotations

import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from typing import Any

MAX_EBOOK_BYTES = 25 * 1024 * 1024
MAX_UNPACKED_BYTES = 40 * 1024 * 1024
BLOCK_TAGS = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "br", "tr"}
SKIP_TAGS = {"script", "style", "head", "nav", "svg"}


class _XhtmlTextExtractor(HTMLParser):
    """提取 EPUB XHTML 正文与首个章节标题，跳过脚本与样式块。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_heading = False
        self.heading = ""
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        low = tag.lower().split(":")[-1]
        if low in SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if low in {"h1", "h2", "h3"} and not self.heading:
            self._in_heading = True
        if low in BLOCK_TAGS:
            self._buf.append("\n")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower().split(":")[-1]
        if low in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if low in {"h1", "h2", "h3"}:
            self._in_heading = False
        if not self._skip_depth and low in BLOCK_TAGS:
            self._buf.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_heading and not self.heading:
            cleaned = " ".join(data.split())
            if cleaned:
                self.heading = cleaned[:100]
        self._buf.append(data)

    def get_text(self) -> str:
        raw = "".join(self._buf)
        lines = [" ".join(line.split()) for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_epub_chapters(raw_bytes: bytes) -> list[dict[str, Any]]:
    """从 EPUB 二进制字节流按 OPF Spine 顺序提取可读英文/双语章节。"""
    if len(raw_bytes) > MAX_EBOOK_BYTES:
        raise ValueError("电子书体积不能超过 25MB。")
    try:
        zf = zipfile.ZipFile(BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("无效的 EPUB 文件格式。") from exc

    with zf:
        total_unpacked = sum(info.file_size for info in zf.infolist())
        if total_unpacked > MAX_UNPACKED_BYTES:
            raise ValueError("EPUB 解压体积超出安全限制（40MB）。")
        names = set(zf.namelist())
        opf_path = ""
        if "META-INF/container.xml" in names:
            root = ET.fromstring(zf.read("META-INF/container.xml"))
            for elem in root.iter():
                if _strip_ns(elem.tag) == "rootfile" and elem.attrib.get("full-path"):
                    opf_path = elem.attrib["full-path"]
                    break
        if not opf_path:
            opf_candidates = [n for n in names if n.lower().endswith(".opf")]
            if not opf_candidates:
                raise ValueError("EPUB 内未找到 OPF 目录清单。")
            opf_path = sorted(opf_candidates)[0]

        opf_dir = posixpath.dirname(opf_path)
        opf_root = ET.fromstring(zf.read(opf_path))
        manifest: dict[str, str] = {}
        spine_ids: list[str] = []
        for elem in opf_root.iter():
            tag = _strip_ns(elem.tag)
            if tag == "item" and elem.attrib.get("id") and elem.attrib.get("href"):
                media = elem.attrib.get("media-type", "")
                if "html" in media or elem.attrib["href"].lower().endswith((".xhtml", ".html", ".htm")):
                    href = elem.attrib["href"].split("#", 1)[0]
                    full = posixpath.normpath(posixpath.join(opf_dir, href)) if opf_dir else posixpath.normpath(href)
                    manifest[elem.attrib["id"]] = full
            elif tag == "itemref" and elem.attrib.get("idref"):
                spine_ids.append(elem.attrib["idref"])

        ordered_files = [manifest[i] for i in spine_ids if i in manifest] or sorted(manifest.values())
        chapters: list[dict[str, Any]] = []
        for doc_path in ordered_files:
            if doc_path not in names:
                continue
            extractor = _XhtmlTextExtractor()
            extractor.feed(zf.read(doc_path).decode("utf-8", errors="ignore"))
            text = extractor.get_text()
            if len(re.findall(r"[A-Za-z]{2,}", text)) < 8:
                continue
            idx = len(chapters) + 1
            first_line = text.split("\n", 1)[0][:80]
            ch_title = extractor.heading or first_line or f"Chapter {idx}"
            chapters.append(
                {
                    "index": idx,
                    "title": ch_title[:100],
                    "char_count": len(text),
                    "preview": text[:180].replace("\n", " "),
                    "text": text[:150000],
                }
            )
        if not chapters:
            raise ValueError("未在 EPUB 中提取到包含有效英文正文的章节。")
        return chapters


def parse_text_chapters(raw_text: str, default_title: str = "导入文档") -> list[dict[str, Any]]:
    """按 Markdown 标题或 Chapter 标题拆分 TXT / MD 长文档；无章节标题时按约 4000 字符安全分篇。"""
    cleaned = raw_text.replace("\ufeff", "").strip()
    if not cleaned:
        raise ValueError("文档内容为空。")
    heading_re = re.compile(r"(?m)^(?:#{1,3}\s+.+|(?:chapter|unit|lesson|part)\s+[0-9ivxlcdm]+.*)$", re.IGNORECASE)
    matches = list(heading_re.finditer(cleaned))
    raw_sections: list[tuple[str, str]] = []
    if matches:
        if matches[0].start() > 40:
            intro = cleaned[: matches[0].start()].strip()
            if len(re.findall(r"[A-Za-z]{2,}", intro)) >= 5:
                raw_sections.append((f"{default_title} - 导读", intro))
        for i, m in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(cleaned)
            head = re.sub(r"^#+\s*", "", m.group(0)).strip()[:100]
            body = cleaned[m.end() : end].strip()
            full_body = f"{head}.\n{body}" if body else head
            if len(re.findall(r"[A-Za-z]{2,}", full_body)) >= 5:
                raw_sections.append((head, full_body))
    else:
        paragraphs = [p.strip() for p in re.split(r"\r?\n\s*\r?\n+", cleaned) if p.strip()]
        buf: list[str] = []
        cur_len = 0
        part_no = 1
        for p in paragraphs:
            if buf and cur_len + len(p) > 4500:
                chunk = "\n\n".join(buf)
                raw_sections.append((f"{default_title} (Part {part_no})", chunk))
                part_no += 1
                buf = [p]
                cur_len = len(p)
            else:
                buf.append(p)
                cur_len += len(p)
        if buf:
            chunk = "\n\n".join(buf)
            title = default_title if part_no == 1 else f"{default_title} (Part {part_no})"
            raw_sections.append((title, chunk))

    chapters: list[dict[str, Any]] = []
    for idx, (ch_title, body) in enumerate(raw_sections, 1):
        if not re.search(r"[A-Za-z]{2,}", body):
            continue
        chapters.append(
            {
                "index": idx,
                "title": ch_title[:100],
                "char_count": len(body),
                "preview": body[:180].replace("\n", " "),
                "text": body[:150000],
            }
        )
    if not chapters:
        raise ValueError("文档中未检测到有效英文内容。")
    return chapters


def parse_ebook_file(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    """根据后缀名自动分派解析 .epub / .md / .txt 文件。"""
    ext = Path(filename or "").suffix.lower()
    stem = Path(filename or "ebook").stem[:80] or "导入读物"
    if ext == ".epub":
        return parse_epub_chapters(raw_bytes)
    if ext in {".txt", ".md", ".markdown"}:
        if len(raw_bytes) > MAX_EBOOK_BYTES:
            raise ValueError("文本文件不能超过 25MB。")
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("gb18030", errors="ignore")
        return parse_text_chapters(text, default_title=stem)
    raise ValueError("仅支持 .epub、.txt 或 .md 格式的电子书/文档。")
