"""网页端自制教材导入工坊服务（对标 Enjoy App / Lute-v3 Bring Your Own Content）。

支持两种免命令行的可视化建课流：
1. 任意英文文章 / 学校课文粘贴建课 -> 自动分句、匹配 77 万词 ECDICT 高频考点词，生成精读点词课包；
2. 上传 .mp3/.wav/.m4a 音频（可选配 .srt 字幕；若无字幕则调用本机离线 faster-whisper 自动转写分句）
   -> 一键生成三阶精听 + Earthworm 逐词听写课包！
严格校验当前档案 allowed_stages 权限，防止跨学段越权写入。
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import uuid
from collections import defaultdict, deque
from io import BytesIO
from pathlib import Path
from threading import Lock
from typing import Any, BinaryIO

from app.services.asr_service import OfflineASRService
from app.services.dictionary_service import DictionaryService
from app.services.lesson_service import LessonService, compute_payload_hash
from app.services.subtitles import parse_srt_lines
from app.services.textbook_archive import AUDIO_TYPES, read_archive, write_archive

_EDIT_LOCK = Lock()
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_WEB_NOISE_RE = re.compile(
    r"(?:难度|单词|词数|字数|读后感|阅读量|浏览量|点赞|评论|收藏数|来源|责编)\s*[：:]"
)


def _split_sentences(raw_text: str) -> list[str]:
    """将粘贴的英文段落智能切分为单句列表（兼容网页复制缺失句号空格的粘连句）。"""
    return [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+|(?<=[a-z][.!?])(?=[A-Z])|\r?\n+", raw_text)
        if s.strip()
    ]


def _is_chinese_translation_line(line: str) -> bool:
    """判定单行是否为纯中文译文（允许包含数字、单位 °C 或极短缩写，但不含完整英文从句）。"""
    if not _CJK_RE.search(line):
        return False
    en_words = re.findall(r"[A-Za-z]{2,}", line)
    return len(en_words) <= 2 and len(_CJK_RE.findall(line)) >= 2


def parse_bilingual_lines(raw_text: str) -> list[dict[str, str]]:
    """解析纯英文或中英双语粘贴文本：过滤网页统计杂讯，并将中文译文自动对齐配对至对应英文句。"""
    if not _CJK_RE.search(raw_text):
        return [{"text": s, "translation": ""} for s in _split_sentences(raw_text)]

    result: list[dict[str, str]] = []
    pending_en_start = 0

    for raw_line in re.split(r"\r?\n+", raw_text):
        line = raw_line.strip()
        if not line:
            continue
        if not re.search(r"[A-Za-z]{2,}", line) and _WEB_NOISE_RE.search(line):
            continue
        if _is_chinese_translation_line(line):
            en_group = result[pending_en_start:]
            if not en_group:
                continue
            cn_parts = [p.strip() for p in re.split(r"(?<=[。！？；])\s*", line) if p.strip()]
            if len(cn_parts) == len(en_group) and len(en_group) > 1:
                for entry, cn in zip(en_group, cn_parts):
                    entry["translation"] = f"{entry['translation']} {cn}".strip()
            else:
                en_group[-1]["translation"] = f"{en_group[-1]['translation']} {line}".strip()
            pending_en_start = len(result)
            continue

        pieces = _split_sentences(line)
        if pieces:
            if pending_en_start == len(result):
                pending_en_start = len(result)
            for p in pieces:
                result.append({"text": p, "translation": ""})

    return result


class CustomPackService:
    """自制图文与无字幕音频课包构建服务。"""

    def __init__(
        self,
        packs_dir: Path,
        lesson_service: LessonService,
        dictionary_service: DictionaryService,
        asr_service: OfflineASRService,
    ) -> None:
        self.packs_dir = packs_dir
        self.lesson_service = lesson_service
        self.dictionary_service = dictionary_service
        self.asr_service = asr_service

    def _extract_keywords(self, sentences: list[str], limit: int = 8) -> list[dict[str, str]]:
        """利用本地 ECDICT 自动从课文中抽取高价值考纲词汇并附带音标释义。"""
        seen: set[str] = set()
        keywords: list[dict[str, str]] = []
        for sent in sentences:
            for tok in re.findall(r"[A-Za-z]{5,}", sent):
                low = tok.lower()
                if low in seen:
                    continue
                seen.add(low)
                hit = self.dictionary_service.lookup(tok)
                if hit.get("found") and hit.get("meaning"):
                    keywords.append(
                        {
                            "word": str(hit["word"]),
                            "phonetic": str(hit.get("phonetic") or ""),
                            "meaning": str(hit["meaning"])[:120],
                            "source_sentence": sent,
                        }
                    )
                    if len(keywords) >= limit:
                        return keywords
        return keywords

    def create_from_text(
        self,
        title: str,
        stage: str,
        text: str,
        allowed_stages: list[str],
    ) -> dict[str, Any]:
        """从粘贴的英文文章一键生成三阶精读/精听 + 逐词听写课包。"""
        if stage not in set(allowed_stages):
            raise PermissionError(f"当前档案无权创建 '{stage}' 学段课包。")
        lines = parse_bilingual_lines(text)
        if not lines:
            raise ValueError("未检测到有效英文句子，请输入至少一句完整英文。")

        has_cn = any(bool(item.get("translation")) for item in lines)
        mode_label = "中英双语智能对齐" if has_cn else "自制文章"
        return self._build(title, stage, lines, mode_label, None)

    def create_from_audio(
        self,
        title: str,
        stage: str,
        audio_filename: str,
        audio_bytes: bytes | BinaryIO,
        srt_text: str,
        allowed_stages: list[str],
    ) -> dict[str, Any]:
        """分块落盘。转写和校验完成前临时文件不进入可扫描课包目录。"""
        if stage not in set(allowed_stages):
            raise PermissionError(f"当前档案无权创建 '{stage}' 学段课包。")
        ext = Path(audio_filename or "audio.wav").suffix.lower()
        if ext not in AUDIO_TYPES:
            raise ValueError("请选择 MP3、WAV、M4A、WebM 或 OGG 音频。")
        self.packs_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.packs_dir) as temp:
            file = Path(temp) / f"source{ext}"
            stream = BytesIO(audio_bytes) if isinstance(audio_bytes, bytes) else audio_bytes
            with file.open("wb") as out:
                shutil.copyfileobj(stream, out, length=1024 * 1024)
            if not file.stat().st_size:
                raise ValueError("上传的音频文件为空。")
            if srt_text.strip():
                lines = parse_srt_lines(srt_text)
                mode = "SRT 字幕解析"
            else:
                try:
                    lines = self.asr_service.transcribe_timed_segments(file)
                except (OSError, IndexError, ValueError) as exc:
                    raise ValueError("无法解码音频，请检查音频格式和音轨。") from exc
                mode = "本地 faster-whisper 离线自动转写"
            if not lines:
                raise ValueError("未识别出英文句子，请检查音频或字幕。")
            return self._build(title, stage, lines, mode, file)

    def _payload(
        self, pack_id: str, title: str, stage: str, lines: list[dict[str, Any]], mode: str, audio: str | None,
    ) -> dict[str, Any]:
        if not 1 <= len(title.strip()) <= 120:
            raise ValueError("请填写 1 至 120 字的课程标题。")
        sentences = [
            {"translation": "", **line, "id": f"{pack_id}-s{idx}"}
            for idx, line in enumerate(lines, 1)
        ]
        texts = [entry["text"] for entry in sentences]
        keywords = self._extract_keywords(texts)
        target = next((s for s in sentences if 4 <= len(s["text"].split()) <= 16), sentences[0])
        source = {"audio": audio} if audio else {}
        items = [
            {
                "id": f"{pack_id}-p1", "type": "passage_tap_word",
                "prompt": f"{mode} · 共 {len(lines)} 句",
                **(source or {"tts_text": " ".join(texts)}),
                "sentences": sentences, "key_words": keywords,
            },
            {
                "id": f"{pack_id}-d1", "type": "dictation",
                "prompt": "核心句逐词听写", **source, "sentences": [target],
                "tts_text": target["text"], "answer_text": target["text"],
                "translation": target["translation"], "vocab": keywords[:3],
            },
        ]
        return {
            "id": pack_id, "version": "1.0.0", "stage": stage, "module": "listening",
            "book": "自制导入工坊教材", "unit_order": 901 if audio else 900,
            "title": title.strip(), "subtitle": f"{mode} · 共 {len(lines)} 句", "items": items,
        }

    def _build(
        self, title: str, stage: str, lines: list[dict[str, Any]], mode: str, audio: Path | None,
    ) -> dict[str, Any]:
        kind = "audio" if audio else "text"
        pack_id = f"custom-{kind}-{uuid.uuid4().hex}"
        payload = self._payload(pack_id, title, stage, lines, mode, f"assets/{audio.name}" if audio else None)
        self.packs_dir.mkdir(parents=True, exist_ok=True)
        pack_dir = self.packs_dir / pack_id
        with tempfile.TemporaryDirectory(dir=self.packs_dir) as temp:
            draft = Path(temp) / pack_id
            draft.mkdir()
            if audio:
                (draft / "assets").mkdir()
                audio.rename(draft / payload["items"][0]["audio"])
            (draft / "lesson.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
            draft.rename(pack_dir)
            try:
                self.lesson_service.import_pack_file(pack_dir / "lesson.json")
            except Exception:
                pack_dir.rename(draft)
                raise
        return {"lesson_id": pack_id, "source_mode": mode, "sentence_count": len(lines),
                "keyword_count": len(payload["items"][0]["key_words"])}

    def _load(self, lesson_id: str, allowed_stages: list[str]) -> tuple[Path, dict[str, Any], str]:
        if not re.fullmatch(r"custom-(?:audio|text)-[a-f0-9]{32}", lesson_id):
            raise ValueError("仅支持管理自制教材。")
        with self.lesson_service.db.transaction() as conn:
            row = conn.execute(
                "SELECT stage, pack_dir, payload_json, content_hash FROM lessons WHERE id=?", (lesson_id,),
            ).fetchone()
        if not row:
            raise KeyError("教材不存在。")
        if row["stage"] not in allowed_stages:
            raise PermissionError("当前档案没有该教材的学段权限。")
        root = (self.packs_dir / lesson_id).resolve()
        if root != self.packs_dir.resolve() / lesson_id or row["pack_dir"] != lesson_id:
            raise ValueError("教材目录异常。")
        return root, json.loads(row["payload_json"]), row["content_hash"]

    def export_pack(self, lesson_id: str, allowed_stages: list[str], output: Path) -> None:
        root, payload, _ = self._load(lesson_id, allowed_stages)
        write_archive(output, root, payload)

    def import_archive(self, stream: BinaryIO, allowed_stages: list[str]) -> dict[str, Any]:
        self.packs_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.packs_dir) as temp:
            doc = read_archive(stream, Path(temp), allowed_stages)
            lines = [line.model_dump(exclude_none=True) for line in doc.lines]
            audio = Path(temp) / doc.audio if doc.audio else None
            return self._build(doc.title, doc.stage, lines, "导入原声" if audio else "导入文章", audio)

    def edit_pack(
        self, lesson_id: str, allowed_stages: list[str], title: str, lines: list[dict[str, str]], revision: str,
    ) -> dict[str, Any]:
        """编辑不改变课程和题目 ID，原声仅允许逐句校对，时间轴从原件复制。"""
        root, payload, current = self._load(lesson_id, allowed_stages)
        if current != revision:
            raise ValueError("教材已经更新，请刷新后再编辑。")
        if not 1 <= len(title.strip()) <= 120:
            raise ValueError("请填写 1 至 120 字的课程标题。")
        passage = payload["items"][0]
        original = passage["sentences"]
        audio = passage.get("audio")
        if audio and len(lines) != len(original):
            raise ValueError("原声教材需保持分句数量不变，以免时间轴错位。")
        if not lines:
            raise ValueError("请至少保留一句正文。")
        cleaned = []
        for i, line in enumerate(lines):
            text, translation = line.get("text", ""), line.get("translation", "")
            if not isinstance(text, str) or not text.strip() or not isinstance(translation, str):
                raise ValueError(f"第 {i+1} 句正文为空或翻译格式有误。")
            clean = {"text": text.strip(), "translation": translation.strip()}
            if audio:
                clean.update({k: original[i][k] for k in ("start_ms", "end_ms") if k in original[i]})
            cleaned.append(clean)
        if not audio and sum(len(line["text"]) for line in cleaned) > 150000:
            raise ValueError("正文最多 150,000 字符。")
        content_changed = len(original) != len(cleaned) or any(
            old["text"] != new["text"] or old.get("translation", "") != new["translation"]
            for old, new in zip(original, cleaned)
        )
        if content_changed:
            mode = passage.get("prompt", "").split(" · ")[0] or "自制教材"
            updated = self._payload(lesson_id, title, payload["stage"], cleaned, mode, audio)
            # 录音以句子 ID 关联。文章按原文匹配，原声按时间轴匹配，避免重排后串句。
            previous = defaultdict(deque)
            for sentence in original:
                previous[sentence["text"]].append(sentence["id"])
            for i, sentence in enumerate(updated["items"][0]["sentences"]):
                ids = previous[sentence["text"]]
                if audio:
                    sentence["id"] = original[i]["id"]
                else:
                    sentence["id"] = ids.popleft() if ids else f"{lesson_id}-s{uuid.uuid4().hex}"
            payload.update(items=updated["items"], subtitle=updated["subtitle"])
        payload["title"] = title.strip()
        if compute_payload_hash(payload) == current:
            return {"lesson_id": lesson_id, "revision": current}
        prefix, _, patch = payload["version"].rpartition(".")
        payload["version"] = f"{prefix}.{int(patch) + 1}" if prefix and patch.isdecimal() else "1.0.1"
        # 同一应用内串行发布，在耗时的词典匹配之后再次确认版本。目录扫描仅识别 */lesson.json。
        file = root / "lesson.json"
        with _EDIT_LOCK, tempfile.TemporaryDirectory(dir=self.packs_dir) as temp:
            backup = Path(temp) / "original.json"
            draft = Path(temp) / "draft.json"
            shutil.copy2(file, backup)
            if compute_payload_hash(json.loads(backup.read_text(encoding="utf-8"))) != current:
                raise ValueError("教材已经更新，请刷新后再编辑。")
            draft.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            draft.replace(file)
            try:
                self.lesson_service.import_pack_file(file)
            except Exception:
                backup.replace(file)
                raise
        return {"lesson_id": lesson_id, "revision": compute_payload_hash(payload)}
