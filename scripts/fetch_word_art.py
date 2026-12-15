"""按词或单元显式补充 Word Atlas CC BY 4.0 原图。"""
import argparse
import json
import re
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / "content"
ATLAS = ROOT / "word-atlas"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words", nargs="*")
    parser.add_argument("--pack")
    args = parser.parse_args()
    words = args.words
    if args.pack:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.pack):
            parser.error("无效课包名称")
        pack = json.loads((ROOT / "packs" / args.pack / "lesson.json").read_text(encoding="utf-8"))
        words.extend(i["word"] for i in pack["items"] if i.get("word"))
    if not words:
        parser.error("请提供英文单词或 --pack 参数")
    data = json.loads((ATLAS / "word-atlas.json").read_text(encoding="utf-8"))
    mapping = {row["w"].casefold(): row["id"] for row in data}
    folder = ATLAS / "img"
    folder.mkdir(exist_ok=True)
    for word in sorted(set(words)):
        slug = mapping.get(word.casefold(), "")
        if not re.fullmatch(r"[a-z0-9_-]+", slug):
            print("Skipped:", word)
            continue
        path = folder / f"{slug}.webp"
        if path.is_file():
            continue
        url = f"https://raw.githubusercontent.com/designfuchen/word-atlas/main/public/atlas/img/{slug}.webp"
        with urlopen(url, timeout=30) as response:
            body = response.read()
        if body[:4] != b"RIFF" or body[8:12] != b"WEBP":
            raise ValueError(f"Invalid WebP: {slug}")
        path.write_bytes(body)
        print("Saved:", slug)


if __name__ == "__main__":
    main()
