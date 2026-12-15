"""本地 SRT 字幕与音频精听课包导入工具。

将本地英文 .srt 字幕（及可选原声音频）自动转化为标准 listening 模块课包：
1. 生成完整短文精听段落（passage_tap_word）；
2. 自动挑选适合听写的短句生成带时间轴的听写题。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.services.subtitles import parse_srt_lines


def parse_srt_sentences(srt_path: Path) -> list[str]:
    """兼容只读取字幕正文的调用。"""
    return [line["text"] for line in parse_srt_lines(srt_path.read_text(encoding="utf-8-sig"))]


def import_srt_to_pack(
    srt_path: Path,
    packs_dir: Path,
    pack_id: str,
    stage: str,
    title: str,
    unit_order: int = 2,
    audio_file: Path | None = None,
) -> Path:
    """将解析出的 SRT 句子写成标准 listening 模块 lesson.json。"""
    lines = parse_srt_lines(srt_path.read_text(encoding="utf-8-sig"))
    sentences = [dict(row, id=f"s{i}", translation="") for i, row in enumerate(lines, 1)]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", pack_id):
        raise ValueError("课包 ID 仅支持英文、数字、下划线与短横线")
    if audio_file and not audio_file.is_file():
        raise FileNotFoundError(audio_file)
    if not sentences:
        raise ValueError(f"No valid subtitle entries found in {srt_path}")

    pack_dir = packs_dir / pack_id
    audio_dir = pack_dir / "audio"
    pack_dir.mkdir(parents=True, exist_ok=False)

    source = {}
    if audio_file:
        audio_dir.mkdir()
        ext = audio_file.suffix.lower() or ".mp3"
        full_audio_rel = f"audio/{pack_id}-full{ext}"
        shutil.copy2(audio_file, pack_dir / full_audio_rel)
        source = {"audio": full_audio_rel}

    items: list[dict[str, Any]] = [
        {
            "id": f"{pack_id}-p1",
            "type": "passage_tap_word",
            "prompt": "导入素材精听：先盲听全段，再对照字幕逐句跟读理解",
            **source,
            "sentences": sentences,
            "key_words": [],
        }
    ]

    # 选取前 2 条长度适中的句子生成听写题
    dictation_candidates = [s for s in sentences if 4 <= len(s["text"].split()) <= 16][:2]
    for idx, sent in enumerate(dictation_candidates, start=1):
        item_id = f"{pack_id}-d{idx}"
        items.append(
            {
                "id": item_id,
                "type": "dictation",
                "prompt": "听写训练：播放音频并完整写出该句",
                **source,
                "sentences": [sent],
                "answer_text": sent["text"],
                "translation": "",
                "vocab": [],
            }
        )

    payload = {
        "id": pack_id,
        "version": "1.0.0",
        "stage": stage,
        "module": "listening",
        "unit_order": unit_order,
        "title": title,
        "subtitle": f"SRT 导入精听 · 共 {len(sentences)} 句字幕 · 含听写训练",
        "items": items,
    }
    out_file = pack_dir / "lesson.json"
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_file


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="Import local .srt subtitle into a listening pack.")
    parser.add_argument("srt", help="Path to .srt subtitle file")
    parser.add_argument("--packs-dir", default="content/packs")
    parser.add_argument("--id", required=True, help="New pack id, e.g. cet6-ted-02")
    parser.add_argument("--stage", required=True, help="Stage name, e.g. cet4 / cet6 / ielts / toefl")
    parser.add_argument("--title", required=True, help="Pack title")
    parser.add_argument("--unit-order", type=int, default=2)
    parser.add_argument("--audio", default="", help="Optional original .mp3/.wav audio file")
    args = parser.parse_args()

    out = import_srt_to_pack(
        srt_path=Path(args.srt).resolve(),
        packs_dir=Path(args.packs_dir).resolve(),
        pack_id=args.id,
        stage=args.stage,
        title=args.title,
        unit_order=args.unit_order,
        audio_file=Path(args.audio).resolve() if args.audio else None,
    )
    print(f"Created listening pack: {out}")


if __name__ == "__main__":
    main()
