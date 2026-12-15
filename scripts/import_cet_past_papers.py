"""从 GitHub 四六级真题开源仓库归档包（cet4.zip / cet6.zip）导入近五年（2021-2026）真题。

数据来源：
- https://github.com/123xzw999/cet4-exam-quiz
- https://github.com/123xzw999/cet6-exam-quiz

导入映射：
1. 仔细阅读（Passage 1 & 2）→ content/packs/{cet4|cet6}-real-{id}/lesson.json（阅读理解模块，含证据句自动对齐与逐题精解）
2. 听力真题高频原句 → content/packs/{cet4|cet6}-real-listen-{year}/lesson.json（听力模块三阶精听 + 逐词听写）
3. 真实作文题目与参考范文 → frontend/src/data/cetWritingPrompts.json（写作纠错模块真题下拉与范文对照）
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT_DIR / "data" / "raw_cet_github"
PACKS_DIR = ROOT_DIR / "content" / "packs"
WRITING_JSON = ROOT_DIR / "frontend" / "src" / "data" / "cetWritingPrompts.json"
TRANSLATION_JSON = ROOT_DIR / "frontend" / "src" / "data" / "cetTranslationPrompts.json"

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_WORD_RE = re.compile(r"[a-z]{3,}")


def _parse_js_paper(raw_text: str) -> dict[str, Any]:
    """解析 (window.__CET*_PAPERS=...)[id]={...}; 格式的单卷 JSON。"""
    text = raw_text.strip()
    idx = text.index("={") + 1
    if text.endswith(";"):
        text = text[:-1]
    return json.loads(text[idx:])


def _split_passage_sentences(passage: str) -> list[dict[str, str]]:
    """清洗段落编号（P1/P2...）并按英文自然句切分，供 ReadingComprehension 逐句点读与证据定位。"""
    cleaned = re.sub(r"(?m)^\s*P\d+\s+", "", passage.strip())
    cleaned = re.sub(r"\r?\n+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    raw_sents = re.split(r"(?<=[.!?])\s+(?=[A-Z\"“'(])", cleaned)
    out: list[dict[str, str]] = []
    for raw in raw_sents:
        s = raw.strip()
        if len(re.findall(r"[A-Za-z]{2,}", s)) < 2:
            if out:
                out[-1]["text"] = f"{out[-1]['text']} {s}".strip()
            continue
        out.append({"id": f"s{len(out) + 1}", "text": s, "translation": ""})
    return out


def _clean_option_text(opt: str) -> str:
    """去除选项前缀 A) / A. 以便组件统一渲染字母徽章。"""
    return re.sub(r"^[A-D]\s*[)\.、．]\s*", "", (opt or "").strip()).strip()


def _format_explain(explain: Any) -> str:
    """将结构化解析字典（定位/信号/替换/词性槽/依据/竞争词/排除）整理为易读的中文考点解析。"""
    if isinstance(explain, str):
        return explain.strip()
    if not isinstance(explain, dict):
        return ""
    parts: list[str] = []
    for key in ("词性槽", "定位", "信号", "替换", "依据", "竞争词", "排除"):
        val = str(explain.get(key) or "").strip()
        if val:
            parts.append(f"【{key}】{val}")
    return " ".join(parts)[:900]


def _match_evidence_sentence(sentences: list[dict[str, str]], explain: Any) -> str:
    """根据解析中的英文定位句与原文逐句词元重合度，自动定位最准确的 evidence_sentence_id。"""
    if not sentences:
        return "s1"
    loc = ""
    if isinstance(explain, dict):
        loc = str(explain.get("定位") or explain.get("依据") or "")
    elif isinstance(explain, str):
        loc = explain
    loc_words = set(_WORD_RE.findall(loc.lower()))
    if len(loc_words) < 3:
        return sentences[0]["id"]
    best_id = sentences[0]["id"]
    best_score = 0.0
    for sent in sentences:
        s_words = set(_WORD_RE.findall(sent["text"].lower()))
        if not s_words:
            continue
        overlap = len(loc_words & s_words)
        score = overlap / max(1.0, len(s_words) ** 0.5)
        if score > best_score:
            best_score = score
            best_id = sent["id"]
    return best_id


def _extract_bilingual_quote(loc_text: str) -> tuple[str, str] | None:
    """从听力解析『定位』字段分离前半段英文原句与后半段中文译文。"""
    text = " ".join((loc_text or "").strip().split())
    if not text or not _CJK_RE.search(text):
        return None
    m = _CJK_RE.search(text)
    if not m or m.start() < 25:
        return None
    en = text[: m.start()].strip(" \"'“”‘’—–-:")
    cn = text[m.start() :].strip()
    en_words = re.findall(r"[A-Za-z]+", en)
    if not (6 <= len(en_words) <= 38) or len(cn) < 6:
        return None
    if _CJK_RE.search(en):
        return None
    return en, cn


def import_stage_zip(stage: str, zip_path: Path) -> dict[str, Any]:
    """导入指定学段（cet4 / cet6）2021–2026 年全部可用真题。"""
    stage_cn = "四级" if stage == "cet4" else "六级"
    reading_book = f"{stage_cn}近五年真题阅读 (2021-2026)"
    cloze_book = f"{stage_cn}近五年15选10选词填空 (2021-2026)"
    listening_book = f"{stage_cn}近五年听力真题精听 (2021-2026)"

    reading_packs = 0
    cloze_packs = 0
    total_rc_questions = 0
    listening_by_year: dict[str, list[tuple[str, str]]] = {}
    writing_prompts: list[dict[str, Any]] = []
    translation_prompts: list[dict[str, Any]] = []
    seen_writing_dirs: set[str] = set()
    seen_trans_src: set[str] = set()

    with zipfile.ZipFile(zip_path) as zf:
        paper_files = sorted(
            (n for n in zf.namelist() if "/data/papers/" in n and n.endswith(".js")),
            reverse=True,
        )
        for order_idx, member in enumerate(paper_files, start=10):
            paper_id = Path(member).stem
            year = paper_id[:4]
            if year < "2021":
                continue
            data = _parse_js_paper(zf.read(member).decode("utf-8"))
            label = str(data.get("label") or paper_id)
            set_name = str(data.get("set") or "")
            passages_map = data.get("passages") or {}
            questions = data.get("questions") or []

            # 1) 仔细阅读（按 passageNo = 1 / 2 分组）
            by_pno: dict[int, list[dict[str, Any]]] = {}
            for q in questions:
                if q.get("part") == "reading":
                    pno = int(q.get("passageNo") or (1 if str(q.get("pref") or "").endswith("1") else 2))
                    by_pno.setdefault(pno, []).append(q)

            rc_items: list[dict[str, Any]] = []
            for pno in sorted(by_pno):
                qlist = by_pno[pno]
                passage_raw = str(
                    passages_map.get(f"reading-{pno}")
                    or next((q.get("passage") for q in qlist if q.get("passage")), "")
                    or ""
                ).strip()
                sentences = _split_passage_sentences(passage_raw)
                if len(sentences) < 3:
                    continue
                rc_qs: list[dict[str, Any]] = []
                for q in qlist:
                    opts_raw = q.get("options") or []
                    ans = str(q.get("answer") or "").strip().upper()[:1]
                    if len(opts_raw) < 2 or ans not in {"A", "B", "C", "D"}:
                        continue
                    letters = ["A", "B", "C", "D"]
                    opts = [{"id": letters[i], "text": _clean_option_text(opts_raw[i])} for i in range(min(4, len(opts_raw)))]
                    ev_id = _match_evidence_sentence(sentences, q.get("explain"))
                    rc_qs.append(
                        {
                            "id": f"q{q.get('no', len(rc_qs) + 1)}",
                            "category": str(q.get("type") or "仔细阅读"),
                            "stem": str(q.get("stem") or "").strip(),
                            "options": opts,
                            "correct_option": ans,
                            "evidence_sentence_id": ev_id,
                            "analysis": _format_explain(q.get("explain")) or f"标准答案为 {ans}。",
                        }
                    )
                if not rc_qs:
                    continue
                total_rc_questions += len(rc_qs)
                rc_items.append(
                    {
                        "id": f"{stage}-real-{paper_id}-p{pno}",
                        "type": "reading_comprehension",
                        "prompt": f"{label} {stage_cn}{set_name} · 仔细阅读 Passage {pno}（共 {len(rc_qs)} 题，限时 10 分钟）",
                        "time_limit_sec": 600,
                        "tts_text": " ".join(s["text"] for s in sentences),
                        "sentences": sentences,
                        "rc_questions": rc_qs,
                    }
                )

            if rc_items:
                pack_id = f"{stage}-real-{paper_id}"
                pack_dir = PACKS_DIR / pack_id
                pack_dir.mkdir(parents=True, exist_ok=True)
                payload = {
                    "id": pack_id,
                    "version": "1.0.0",
                    "stage": stage,
                    "module": "reading",
                    "book": reading_book,
                    "unit_order": order_idx,
                    "title": f"{label} {stage_cn}{set_name} 仔细阅读真题",
                    "subtitle": f"历年真题 · {len(rc_items)} 篇精读 / {sum(len(i['rc_questions']) for i in rc_items)} 道考题（含证据定位与逐题精解）",
                    "items": rc_items,
                }
                (pack_dir / "lesson.json").write_text(
                    json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                )
                reading_packs += 1

            # 2) 收集听力真题定位双语句（按年份归档）
            bucket = listening_by_year.setdefault(year, [])
            seen_en = {en.lower() for en, _ in bucket}
            for q in questions:
                if q.get("part") != "listening":
                    continue
                exp = q.get("explain")
                if isinstance(exp, dict) and exp.get("定位"):
                    pair = _extract_bilingual_quote(str(exp["定位"]))
                    if pair and pair[0].lower() not in seen_en and len(bucket) < 12:
                        seen_en.add(pair[0].lower())
                        bucket.append(pair)

            # 3) 收集写作真题（保留每套独立不重复的真题，按最新年份排序）
            writing = (data.get("subjective") or {}).get("writing") or {}
            directions = str(writing.get("directions") or "").strip()
            model_essay = str(writing.get("model") or "").strip()
            if directions and len(directions) > 40:
                norm_dir = " ".join(directions.lower().split())[:120]
                if norm_dir not in seen_writing_dirs and len(writing_prompts) < 12:
                    seen_writing_dirs.add(norm_dir)
                    writing_prompts.append(
                        {
                            "id": f"{stage}-real-writing-{paper_id}",
                            "stageLabel": f"{stage.upper()} 真题 · {label}{set_name}",
                            "title": f"{label} {stage_cn}{set_name} 写作真题",
                            "prompt": directions,
                            "targetWords": 150 if stage == "cet4" else 180,
                            "rubricTips": [
                                "紧扣真题 Directions 要求，三段式结构（亮明观点 → 论据展开 → 总结建议）。",
                                "写完后先运行本地 Harper 语法拼写检查，再展开对比高分参考范文积累地道句式。",
                            ],
                            "modelEssay": model_essay,
                        }
                    )

            # 4) 15选10 选词填空真题课包
            cqs = sorted((q for q in questions if q.get("part") == "cloze"), key=lambda x: int(x.get("no") or 0))
            cloze_passage = str(
                passages_map.get("cloze") or (cqs[0].get("passage") if cqs else "") or ""
            ).strip()
            wb = cqs[0].get("wordBank") if cqs and isinstance(cqs[0].get("wordBank"), dict) else {}
            if len(cqs) == 10 and len(cloze_passage) > 200 and len(wb) >= 10:
                word_bank = [{"id": str(k).upper(), "word": str(v).strip()} for k, v in sorted(wb.items())]
                blanks = [
                    {
                        "no": int(q.get("no") or (26 + i)),
                        "answer": str(q.get("answer") or "").strip().upper()[:1],
                        "word": str(q.get("answerText") or wb.get(str(q.get("answer") or "").upper(), "")).strip(),
                        "analysis": _format_explain(q.get("explain")) or "",
                    }
                    for i, q in enumerate(cqs)
                ]
                if all(b["answer"] in {w["id"] for w in word_bank} for b in blanks):
                    cp_id = f"{stage}-cloze-{paper_id}"
                    cp_dir = PACKS_DIR / cp_id
                    cp_dir.mkdir(parents=True, exist_ok=True)
                    cp_payload = {
                        "id": cp_id,
                        "version": "1.0.0",
                        "stage": stage,
                        "module": "reading",
                        "book": cloze_book,
                        "unit_order": 200 + order_idx,
                        "title": f"{label} {stage_cn}{set_name} 选词填空 (15选10)",
                        "subtitle": "历年真题词库完形 · 词性槽判定 + 竞争词辨析 + 错词一键入复习",
                        "items": [
                            {
                                "id": f"{cp_id}-c1",
                                "type": "banked_cloze",
                                "prompt": f"{label} {stage_cn}{set_name} 选词填空（从 15 词词库中选出 10 词填入空白，每词限用一次）",
                                "passage_text": cloze_passage,
                                "word_bank": word_bank,
                                "blanks": blanks,
                            }
                        ],
                    }
                    (cp_dir / "lesson.json").write_text(
                        json.dumps(cp_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                    )
                    cloze_packs += 1

            # 5) 段落汉译英真题
            trans = (data.get("subjective") or {}).get("translation") or {}
            src_zh = str(trans.get("source") or "").strip()
            ref_en = str(trans.get("reference") or "").strip()
            if src_zh and len(src_zh) > 30:
                norm_src = " ".join(src_zh.split())[:80]
                if norm_src not in seen_trans_src and len(translation_prompts) < 12:
                    seen_trans_src.add(norm_src)
                    translation_prompts.append(
                        {
                            "id": f"{stage}-real-trans-{paper_id}",
                            "stageLabel": f"{stage.upper()} 汉译英 · {label}{set_name}",
                            "title": f"{label} {stage_cn}{set_name} 段落翻译真题",
                            "prompt": f"请将以下段落翻译为地道英文：\n{src_zh}",
                            "targetWords": 130 if stage == "cet4" else 160,
                            "modelEssay": ref_en,
                            "category": "translation",
                        }
                    )

    # 写出按年份聚合的近五年听力真题精听 + 逐词听写课包
    listening_packs = 0
    for idx, year in enumerate(sorted(listening_by_year.keys(), reverse=True), start=20):
        pairs = listening_by_year[year]
        if len(pairs) < 4:
            continue
        pack_id = f"{stage}-real-listen-{year}"
        pack_dir = PACKS_DIR / pack_id
        pack_dir.mkdir(parents=True, exist_ok=True)
        sents = [{"id": f"{pack_id}-s{i+1}", "text": en, "translation": cn} for i, (en, cn) in enumerate(pairs)]
        dict_target = next((p for p in pairs if 7 <= len(p[0].split()) <= 16), pairs[0])
        payload = {
            "id": pack_id,
            "version": "1.0.0",
            "stage": stage,
            "module": "listening",
            "book": listening_book,
            "unit_order": idx,
            "title": f"{year} 年{stage_cn}听力真题核心答案句精听",
            "subtitle": f"精选 {len(sents)} 句 {year} 年真实考场定位原句 · 三阶盲听 + Earthworm 逐词听写",
            "items": [
                {
                    "id": f"{pack_id}-p1",
                    "type": "passage_tap_word",
                    "prompt": f"盲听 {year} 年{stage_cn}听力真题核心答案句，支持单句循环、任意词查义与中英对照：",
                    "tts_text": " ".join(s["text"] for s in sents),
                    "sentences": sents,
                    "key_words": [],
                },
                {
                    "id": f"{pack_id}-d1",
                    "type": "dictation",
                    "prompt": f"{year} 年{stage_cn}听力真题高频句逐词听写（按 Alt+R 重播）：",
                    "tts_text": dict_target[0],
                    "answer_text": dict_target[0],
                    "translation": dict_target[1],
                    "vocab": [],
                },
            ],
        }
        (pack_dir / "lesson.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        listening_packs += 1

    return {
        "stage": stage,
        "reading_packs": reading_packs,
        "cloze_packs": cloze_packs,
        "rc_questions": total_rc_questions,
        "listening_packs": listening_packs,
        "writing_prompts": writing_prompts,
        "translation_prompts": translation_prompts,
    }


def main() -> None:
    """执行近五年（2021-2026）四六级真题全量转换导入。"""
    cet4_res = import_stage_zip("cet4", RAW_DIR / "cet4.zip")
    cet6_res = import_stage_zip("cet6", RAW_DIR / "cet6.zip")

    all_writing = cet4_res["writing_prompts"] + cet6_res["writing_prompts"]
    WRITING_JSON.parent.mkdir(parents=True, exist_ok=True)
    WRITING_JSON.write_text(json.dumps(all_writing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    all_trans = cet4_res["translation_prompts"] + cet6_res["translation_prompts"]
    TRANSLATION_JSON.write_text(json.dumps(all_trans, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"CET-4: reading={cet4_res['reading_packs']}, cloze={cet4_res['cloze_packs']}, "
        f"listening={cet4_res['listening_packs']}, writing={len(cet4_res['writing_prompts'])}, trans={len(cet4_res['translation_prompts'])}"
    )
    print(
        f"CET-6: reading={cet6_res['reading_packs']}, cloze={cet6_res['cloze_packs']}, "
        f"listening={cet6_res['listening_packs']}, writing={len(cet6_res['writing_prompts'])}, trans={len(cet6_res['translation_prompts'])}"
    )


if __name__ == "__main__":
    main()
