"""77 万词 skywind3000/ECDICT 标准离线英汉大词典与词形还原（Lemmatization）查询服务。

核心能力：
1. 优先直连本地只读 data/models/dict/ecdict.sqlite（770,611 词条），提供完整音标、中文释义、英文释义、
   柯林斯星级（Collins 1~5★）、牛津 3000 核心词标识、全考纲标签（ZK/GK/CET4/CET6/KY/IELTS/TOEFL/GRE）
   以及 ECDICT 原生 exchange 词根反向追踪（如 0:go 自动跳回词根词条）；
2. 同时保留本地课包精讲词条表（dictionary_entries）作为小学 PEP 精讲与自定义词汇补充兜底；
3. < 1ms 纯本地查询，零外部网络请求。
"""

from __future__ import annotations

from contextlib import ExitStack, closing
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from app.db.database import Database

TAG_LABELS: dict[str, str] = {
    "zk": "中考",
    "gk": "高考",
    "cet4": "四级",
    "cet6": "六级",
    "ky": "考研",
    "toefl": "托福",
    "ielts": "雅思",
    "gre": "GRE",
}

IRREGULAR_LEMMAS: dict[str, str] = {
    "am": "be", "is": "be", "are": "be", "was": "be", "were": "be", "been": "be", "being": "be",
    "has": "have", "had": "have", "having": "have", "does": "do", "did": "do", "done": "do",
    "went": "go", "gone": "go", "children": "child", "mice": "mouse", "teeth": "tooth",
    "feet": "foot", "men": "man", "women": "woman", "people": "person", "leaves": "leaf",
    "taught": "teach", "bought": "buy", "brought": "bring", "thought": "think", "caught": "catch",
    "found": "find", "built": "build", "kept": "keep", "felt": "feel", "left": "leave",
    "lost": "lose", "paid": "pay", "said": "say", "sold": "sell", "told": "tell",
    "stood": "stand", "understood": "understand", "began": "begin", "begun": "begin",
    "broke": "break", "broken": "break", "chose": "choose", "chosen": "choose",
    "drove": "drive", "driven": "drive", "ate": "eat", "eaten": "eat", "fell": "fall",
    "fallen": "fall", "flew": "fly", "flown": "fly", "forgot": "forget", "forgotten": "forget",
    "gave": "give", "given": "give", "grew": "grow", "grown": "grow", "knew": "know",
    "known": "know", "rose": "rise", "risen": "rise", "ran": "run", "saw": "see", "seen": "see",
    "sat": "sit", "spoke": "speak", "spoken": "speak", "took": "take", "taken": "take",
    "wore": "wear", "worn": "wear", "wrote": "write", "written": "write",
    "better": "good", "best": "good", "worse": "bad", "worst": "bad", "further": "far",
}

CORE_SEED_WORDS: list[tuple[str, str, str, str, str]] = [
    ("be", "/biː/", "v.", "是；存在", "核心"),
    ("have", "/hæv/", "v.", "有；已经", "核心"),
    ("do", "/duː/", "v.", "做；执行", "核心"),
    ("researcher", "/rɪˈsɜːtʃər/", "n.", "研究人员；学者", "学术"),
    ("study", "/ˈstʌdi/", "n./v.", "学习；研究", "四级"),
    ("balance", "/ˈbæləns/", "n./v.", "平衡；权衡", "四级"),
]


def format_tags(raw_tag: str) -> str:
    """将 ECDICT 英文缩写考纲标签转换为易读中文标签串。"""
    parts = [TAG_LABELS.get(t.lower(), t.upper()) for t in (raw_tag or "").split() if t.strip()]
    return " / ".join(parts)


def parse_exchange_lemma(exchange: str) -> str | None:
    """解析 ECDICT exchange 字段中的 0:<base_lemma> 原形指针。"""
    for seg in (exchange or "").split("/"):
        if seg.startswith("0:") and len(seg) > 2:
            return seg[2:].strip()
    return None


def generate_lemma_candidates(raw_word: str) -> list[str]:
    """根据输入词形生成按优先级排列的原形候选列表。"""
    cleaned = re.sub(r"^[^a-zA-Z'-]+|[^a-zA-Z'-]+$", "", raw_word.strip()).lower()
    if not cleaned:
        return []
    candidates: list[str] = [cleaned]

    def _add(w: str) -> None:
        if len(w) >= 2 and w not in candidates:
            candidates.append(w)

    if cleaned in IRREGULAR_LEMMAS:
        _add(IRREGULAR_LEMMAS[cleaned])
    if cleaned.endswith("ies") and len(cleaned) > 4:
        _add(cleaned[:-3] + "y")
    if cleaned.endswith("es") and len(cleaned) > 3:
        _add(cleaned[:-2])
        _add(cleaned[:-1])
    if cleaned.endswith("s") and not cleaned.endswith("ss") and len(cleaned) > 3:
        _add(cleaned[:-1])
    if cleaned.endswith("ied") and len(cleaned) > 4:
        _add(cleaned[:-3] + "y")
    if cleaned.endswith("ed") and len(cleaned) > 3:
        base = cleaned[:-2]
        _add(base)
        _add(cleaned[:-1])
        if len(base) >= 3 and base[-1] == base[-2]:
            _add(base[:-1])
    if cleaned.endswith("ing") and len(cleaned) > 4:
        base = cleaned[:-3]
        _add(base)
        _add(base + "e")
        if len(base) >= 3 and base[-1] == base[-2]:
            _add(base[:-1])
    if cleaned.endswith("ly") and len(cleaned) > 4:
        _add(cleaned[:-2])
        if cleaned.endswith("ily"):
            _add(cleaned[:-3] + "y")
    for suf in ("er", "est"):
        if cleaned.endswith(suf) and len(cleaned) > len(suf) + 2:
            base = cleaned[: -len(suf)]
            _add(base)
            _add(base + "e")
            if base.endswith("i"):
                _add(base[:-1] + "y")
    return candidates


class DictionaryService:
    """融合 77 万词 ECDICT SQLite 与本地精讲词库的离线词典服务。"""

    def __init__(self, db: Database, packs_dir: Path, models_dir: Path | None = None) -> None:
        self.db = db
        self.packs_dir = packs_dir
        self.models_dir = models_dir

    def _ecdict_path(self) -> Path | None:
        """返回本地 ecdict.sqlite 路径（若已部署）。"""
        if not self.models_dir:
            return None
        p = self.models_dir / "dict" / "ecdict.sqlite"
        return p if p.is_file() else None

    def is_ecdict_ready(self) -> bool:
        """检查 77 万词 ECDICT 离线大词典是否已就绪。"""
        return self._ecdict_path() is not None

    def ensure_indexed(self) -> int:
        """若存在 ecdict.sqlite 则仅索引种子与小学精讲词，避免全量扫盘阻塞启动。"""
        with self.db.transaction() as conn:
            existing = int(conn.execute("SELECT COUNT(*) FROM dictionary_entries").fetchone()[0])
            if existing > 0:
                return existing

        entries: dict[str, tuple[str, str, str, str, str, str, str]] = {}
        for word, phonetic, pos, meaning, tag in CORE_SEED_WORDS:
            entries[word.lower()] = (word.lower(), word, phonetic, pos, meaning, tag, "")

        # 若无 ecdict.sqlite（如最小单测目录），回退扫描当前课包目录构建离线索引
        scan_all = not self.is_ecdict_ready()
        if self.packs_dir.exists():
            pattern = "*/lesson.json" if scan_all else "primary-*/lesson.json"
            for lesson_file in sorted(self.packs_dir.glob(pattern)):
                try:
                    data = json.loads(lesson_file.read_text(encoding="utf-8"))
                except Exception:
                    continue
                stage = str(data.get("stage", ""))
                for item in data.get("items", []):
                    word = str(item.get("word") or "").strip()
                    meaning = str(item.get("meaning") or "").strip()
                    if word and meaning:
                        pairs = item.get("examples_pairs") or []
                        ex = str(pairs[0][0]) if pairs and pairs[0] else str(item.get("example") or "")
                        entries[word.lower()] = (
                            word.lower(),
                            word,
                            str(item.get("phonetic") or ""),
                            str(item.get("pos") or ""),
                            meaning,
                            stage,
                            ex,
                        )

        with self.db.transaction() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO dictionary_entries
                    (word_lower, word, phonetic, pos, meaning, tag, example)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                list(entries.values()),
            )
        return len(entries)

    @staticmethod
    def _lookup_ecdict(conn: sqlite3.Connection, candidates: list[str], raw_word: str) -> dict[str, Any] | None:
        for cand in candidates:
            row = conn.execute(
                "SELECT * FROM entries WHERE word = ? COLLATE NOCASE LIMIT 1",
                (cand,),
            ).fetchone()
            if not row:
                continue
            # 若当前命中项仅是变形词且指向 0:base_lemma，则合并词根的星级、考纲标签与完整释义
            base_lemma = parse_exchange_lemma(str(row["exchange"] or ""))
            if base_lemma and base_lemma.lower() != str(row["word"]).lower():
                base_row = conn.execute(
                    "SELECT * FROM entries WHERE word = ? COLLATE NOCASE LIMIT 1",
                    (base_lemma,),
                ).fetchone()
                if base_row and str(base_row["translation"] or "").strip():
                    row = base_row

            raw_trans = str(row["translation"] or "").replace("\\n", "\n").strip()
            lines = [ln.strip() for ln in raw_trans.splitlines() if ln.strip()]
            meaning = "；".join(lines[:3]) if lines else str(row["definition"] or "").strip()
            if not meaning:
                continue
            ph = str(row["phonetic"] or "").strip()
            phonetic = f"/{ph}/" if ph and not ph.startswith("/") else ph
            en_defs = str(row["definition"] or "").replace("\\n", "\n").splitlines()
            return {
                "found": True,
                "query": raw_word,
                "word": str(row["word"]),
                "phonetic": phonetic,
                "pos": str(row["pos"] or ""),
                "meaning": meaning,
                "definition": en_defs[0].strip() if en_defs else "",
                "collins": int(row["collins"] or 0),
                "oxford": bool(row["oxford"]),
                "tag": format_tags(str(row["tag"] or "")),
                "example": "",
            }
        return None

    def lookup(self, raw_word: str) -> dict[str, Any]:
        return self.lookup_many([raw_word])[raw_word]

    def lookup_many(self, words: list[str]) -> dict[str, dict[str, Any]]:
        """单次批量查询共享只读词典连接，未命中时才打开课包索引连接。"""
        results = {}
        if not words:
            return results
        with ExitStack() as stack:
            ecdict = local = None
            path = self._ecdict_path()
            if path:
                uri = path.resolve().as_uri() + "?mode=ro"
                ecdict = stack.enter_context(closing(sqlite3.connect(uri, uri=True, timeout=5.0)))
                ecdict.row_factory = sqlite3.Row
            for word in words:
                candidates = generate_lemma_candidates(word)
                if not candidates:
                    results[word] = {"found": False, "query": word}
                    continue
                hit = self._lookup_ecdict(ecdict, candidates, word) if ecdict else None
                if not hit:
                    if local is None:
                        local = stack.enter_context(self.db.transaction())
                    hit = self._lookup_local(local, candidates, word)
                results[word] = hit
        return results

    @staticmethod
    def _lookup_local(conn: sqlite3.Connection, candidates: list[str], raw_word: str) -> dict[str, Any]:
        placeholders = ",".join("?" for _ in candidates)
        rows = conn.execute(
            f"SELECT * FROM dictionary_entries WHERE word_lower IN ({placeholders})", candidates
        ).fetchall()
        by_key = {str(r["word_lower"]): dict(r) for r in rows}
        for cand in candidates:
            if cand in by_key:
                hit = by_key[cand]
                return {
                    "found": True,
                    "query": raw_word,
                    "word": hit["word"],
                    "phonetic": hit["phonetic"],
                    "pos": hit["pos"],
                    "meaning": hit["meaning"],
                    "collins": 0,
                    "oxford": False,
                    "tag": format_tags(str(hit["tag"] or "")),
                    "example": hit["example"],
                }
        return {"found": False, "query": raw_word}
