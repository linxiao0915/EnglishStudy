"""从本地 77 万词 ECDICT 标准库提取完整 IELTS（雅思）考纲全量词汇并生成分级词书课包。

按柯林斯星级（5星->1星）与当代语料库词频（COCA/BNC 高频优先）科学排序，每单元 25 词。
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from import_vocab_pack import build_vocab_packs  # noqa: E402


def extract_ielts_entries(ecdict_path: Path) -> list[dict[str, str]]:
    """从 ecdict.sqlite 提取全部带 ielts 考纲标签的核心词条。"""
    conn = sqlite3.connect(str(ecdict_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT word, phonetic, translation, definition, collins, frq
            FROM entries
            WHERE (' ' || COALESCE(tag, '') || ' ') LIKE '% ielts %'
              AND word NOT LIKE '% %'
              AND COALESCE(translation, '') != ''
            ORDER BY
              COALESCE(collins, 0) DESC,
              CASE WHEN COALESCE(frq, 0) > 0 THEN frq ELSE 999999 END ASC,
              word ASC
            """
        ).fetchall()
    finally:
        conn.close()

    entries: list[dict[str, str]] = []
    for r in rows:
        raw_trans = str(r["translation"] or "").replace("\\n", "\n")
        lines = [ln.strip() for ln in raw_trans.splitlines() if ln.strip() and not ln.strip().startswith("[网络]")]
        meaning = "；".join(lines[:2]) if lines else raw_trans.splitlines()[0].strip()
        ph = str(r["phonetic"] or "").strip()
        phonetic = f"/{ph}/" if ph and not ph.startswith("/") else ph
        defn = str(r["definition"] or "").replace("\\n", "\n").splitlines()
        en_def = defn[0].strip() if defn and defn[0].strip() else ""
        entries.append(
            {
                "word": str(r["word"]).strip(),
                "phonetic": phonetic,
                "meaning": meaning[:240],
                "example": en_def[:220],
                "translation": f"柯林斯 {int(r['collins'] or 0)}★" if int(r["collins"] or 0) > 0 else "IELTS 核心词",
            }
        )
    return entries


def main() -> None:
    """命令行入口。"""
    ecdict_path = ROOT / "data" / "models" / "dict" / "ecdict.sqlite"
    if not ecdict_path.is_file():
        raise FileNotFoundError(f"ecdict.sqlite not found at {ecdict_path}")

    entries = extract_ielts_entries(ecdict_path)
    packs = build_vocab_packs(
        entries=entries,
        packs_dir=ROOT / "content" / "packs",
        pack_prefix="ielts-vocab",
        stage="ielts",
        title_prefix="雅思 IELTS 核心考纲词书",
        start_unit=2,
        chunk_size=25,
        book_name="雅思 IELTS 考纲核心全词库（柯林斯高频序）",
        on_demand_tts=True,
    )
    print(f"Imported {len(entries)} IELTS words across {len(packs)} units!")


if __name__ == "__main__":
    main()
