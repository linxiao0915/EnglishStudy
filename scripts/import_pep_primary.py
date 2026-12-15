"""人教版 PEP 小学三至六年级词汇点读数据导入工具。

支持从 JSON 数组（或直接从点读 HTML 文件提取 var DATA = [...]）批量生成
小学 primary 学段 vocabulary 模块标准课包，完整保留：
音标、词性、精讲标记、多条双语例句、记忆点、词根、词缀、固定搭配、词形变化、文化背景与双语小故事。
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def load_books_from_path(source: Path) -> list[dict[str, Any]]:
    """从 JSON 文件或含 var DATA = [...] 的 HTML 文件加载 PEP 册别数据。"""
    text = source.read_text(encoding="utf-8")
    if source.suffix.lower() == ".json":
        return list(json.loads(text))
    match = re.search(r"var\s+DATA\s*=\s*(\[.*?\]);", text, re.DOTALL)
    if not match:
        raise ValueError(f"Could not find 'var DATA = [...];' in {source}")
    return list(json.loads(match.group(1)))


def convert_word_item(pack_id: str, idx: int, raw: dict[str, Any]) -> dict[str, Any]:
    """将单条 PEP 词卡转换为标准 vocab_drill 条目（无损保留精讲字段）。"""
    word = str(raw["w"]).strip()
    ex_pairs = raw.get("ex") or []
    first_en = str(ex_pairs[0][0]) if ex_pairs else ""
    first_cn = str(ex_pairs[0][1]) if ex_pairs and len(ex_pairs[0]) > 1 else ""

    item: dict[str, Any] = {
        "id": f"{pack_id}-w{idx}",
        "type": "vocab_drill",
        "prompt": "听音认读词义与例句，展开精讲理解词源与故事，再完成拼写自测",
        "word": word,
        "phonetic": str(raw.get("ipa") or "").strip(),
        "pos": str(raw.get("pos") or "").strip(),
        "core": bool(raw.get("core", False)),
        "meaning": str(raw.get("cn") or "").strip(),
        "example": first_en,
        "translation": first_cn,
        "examples_pairs": ex_pairs,
        "tts_text": word,
    }
    for key in ("tip", "root", "affix", "colloc", "forms", "culture", "story"):
        if raw.get(key):
            item[key] = raw[key]
    return item


def import_pep_books(books: list[dict[str, Any]], packs_dir: Path) -> tuple[int, int]:
    """将 PEP 册别与主题批量写出为标准 vocabulary 模块 lesson.json。"""
    pack_count = 0
    word_count = 0
    global_order = 10

    for book in books:
        book_id = str(book["id"]).strip()
        book_label = str(book["label"]).strip()
        book_name = f"PEP {book_label}"
        for theme_idx, theme in enumerate(book.get("themes", []), start=1):
            global_order += 1
            pack_id = f"pep-{book_id}-{theme_idx:02d}"
            pack_dir = packs_dir / pack_id
            pack_dir.mkdir(parents=True, exist_ok=True)

            words = theme.get("words", [])
            items = [convert_word_item(pack_id, i, w) for i, w in enumerate(words, start=1)]
            core_cnt = sum(1 for w in words if w.get("core"))
            subtitle = f"{theme.get('en', '')} · 共 {len(items)} 词"
            if core_cnt:
                subtitle += f"（含 {core_cnt} 个深度精讲词）"

            payload = {
                "id": pack_id,
                "version": "1.0.0",
                "stage": "primary",
                "module": "vocabulary",
                "book": book_name,
                "unit_order": global_order,
                "title": f"{book_label} · {theme['name']}",
                "subtitle": subtitle,
                "items": items,
            }
            (pack_dir / "lesson.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            pack_count += 1
            word_count += len(items)

    return pack_count, word_count


def main() -> None:
    """命令行入口：支持传入多个 JSON/HTML 源文件。"""
    parser = argparse.ArgumentParser(description="Import PEP Primary 3-6 vocab data into EnglishStudy packs.")
    parser.add_argument("sources", nargs="+", help="One or more .json or .html source files")
    parser.add_argument("--packs-dir", default="content/packs")
    args = parser.parse_args()

    all_books: list[dict[str, Any]] = []
    for src in args.sources:
        all_books.extend(load_books_from_path(Path(src).resolve()))

    packs, words = import_pep_books(all_books, Path(args.packs_dir).resolve())
    print(f"Imported PEP Primary: {len(all_books)} books, {packs} theme packs, {words} words.")


if __name__ == "__main__":
    main()
