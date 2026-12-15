"""分级词库批量切分导入工具。

支持将开源词表（兼容 KyleBing/english-vocabulary JSON 格式、通用 JSON 数组或 TSV/CSV）
自动按每单元指定词数切分为标准 vocabulary 模块课包，写入 content/packs/。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def parse_vocab_file(source_path: Path) -> list[dict[str, str]]:
    """解析 JSON / TSV / CSV 词表文件，统一返回标准词条列表。"""
    suffix = source_path.suffix.lower()
    entries: list[dict[str, str]] = []

    if suffix == ".json":
        raw = json.loads(source_path.read_text(encoding="utf-8"))
        for row in raw:
            word = str(row.get("word") or "").strip()
            if not word:
                continue
            # 兼容 KyleBing 格式（translations: [{translation, type}]）与通用字段
            meaning = str(row.get("meaning") or "").strip()
            if not meaning and isinstance(row.get("translations"), list):
                parts = [
                    f"{t.get('type', '')}. {t.get('translation', '')}".strip(". ")
                    for t in row["translations"][:2]
                    if t.get("translation")
                ]
                meaning = "；".join(parts)
            phonetic = str(row.get("phonetic") or row.get("us") or "").strip()
            example = str(row.get("example") or "").strip()
            if not example and isinstance(row.get("phrases"), list) and row["phrases"]:
                example = str(row["phrases"][0].get("phrase") or "").strip()
            translation = str(row.get("translation") or "").strip()
            entries.append(
                {
                    "word": word,
                    "phonetic": phonetic,
                    "meaning": meaning or "（待补充释义）",
                    "example": example,
                    "translation": translation,
                }
            )
        return entries

    delimiter = "\t" if suffix == ".tsv" else ","
    with source_path.open("r", encoding="utf-8-sig", newline="") as fp:
        reader = csv.DictReader(fp, delimiter=delimiter)
        for row in reader:
            word = str(row.get("word") or "").strip()
            if not word:
                continue
            entries.append(
                {
                    "word": word,
                    "phonetic": str(row.get("phonetic") or "").strip(),
                    "meaning": str(row.get("meaning") or "（待补充释义）").strip(),
                    "example": str(row.get("example") or "").strip(),
                    "translation": str(row.get("translation") or "").strip(),
                }
            )
    return entries


def build_vocab_packs(
    entries: list[dict[str, str]],
    packs_dir: Path,
    pack_prefix: str,
    stage: str,
    title_prefix: str,
    start_unit: int = 2,
    chunk_size: int = 10,
    book_name: str = "",
    on_demand_tts: bool = False,
) -> list[Path]:
    """按 chunk_size 切分并写出标准 vocabulary 模块 lesson.json 文件。"""
    created: list[Path] = []
    for chunk_idx in range(0, len(entries), chunk_size):
        unit_no = start_unit + (chunk_idx // chunk_size)
        chunk = entries[chunk_idx : chunk_idx + chunk_size]
        pack_id = f"{pack_prefix}-{unit_no:03d}" if len(entries) > chunk_size * 90 else f"{pack_prefix}-{unit_no:02d}"
        pack_dir = packs_dir / pack_id
        pack_dir.mkdir(parents=True, exist_ok=True)

        items: list[dict[str, Any]] = []
        for idx, entry in enumerate(chunk, start=1):
            item_id = f"{pack_id}-w{idx}"
            tts = f"{entry['word']}. {entry['example']}".strip()
            item_obj: dict[str, Any] = {
                "id": item_id,
                "type": "vocab_drill",
                "prompt": "先听音认读词义与例句，再完成拼写自测",
                "word": entry["word"],
                "phonetic": entry["phonetic"],
                "meaning": entry["meaning"],
                "example": entry["example"],
                "translation": entry["translation"],
                "tts_text": tts,
            }
            if not on_demand_tts:
                item_obj["audio"] = f"audio/{item_id}.mp3"
            items.append(item_obj)

        payload: dict[str, Any] = {
            "id": pack_id,
            "version": "1.0.0",
            "stage": stage,
            "module": "vocabulary",
            "unit_order": unit_no,
            "title": f"{title_prefix} Unit {unit_no}",
            "subtitle": f"共 {len(items)} 词 · 认读拼写 · 可选自动加入复习队列",
            "items": items,
        }
        if book_name:
            payload["book"] = book_name
        out_file = pack_dir / "lesson.json"
        out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        created.append(out_file)
    return created


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="Import open-source vocab list into EnglishStudy packs.")
    parser.add_argument("source", help="Path to .json / .csv / .tsv vocab file")
    parser.add_argument("--packs-dir", default="content/packs")
    parser.add_argument("--prefix", required=True, help="Pack ID prefix, e.g. cet4-vocab")
    parser.add_argument("--stage", required=True, help="Stage name, e.g. primary / cet4 / ielts")
    parser.add_argument("--title", required=True, help="Unit title prefix, e.g. 四级核心词书")
    parser.add_argument("--start-unit", type=int, default=2)
    parser.add_argument("--chunk-size", type=int, default=10)
    parser.add_argument("--book", default="", help="Book group display name")
    parser.add_argument("--on-demand-tts", action="store_true", help="Use /api/tts/speak cache instead of static audio files")
    args = parser.parse_args()

    entries = parse_vocab_file(Path(args.source).resolve())
    created = build_vocab_packs(
        entries=entries,
        packs_dir=Path(args.packs_dir).resolve(),
        pack_prefix=args.prefix,
        stage=args.stage,
        title_prefix=args.title,
        start_unit=args.start_unit,
        chunk_size=args.chunk_size,
        book_name=args.book,
        on_demand_tts=args.on_demand_tts,
    )
    print(f"Imported {len(entries)} word(s) into {len(created)} pack(s).")


if __name__ == "__main__":
    main()
