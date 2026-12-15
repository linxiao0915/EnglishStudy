"""基于本地 spaCy 词性句法与 77 万词 ECDICT 的智能篇章完形与语法填空出题服务。

支持两种真题训练模式：
1. vocab（考纲实词选词完形）：聚焦名词、实义动词、形容词、副词，同词性干扰项 + 词典释义解析；
2. grammar（语法结构虚词填空）：聚焦介词、连词、关系词与助动词，同语法类别干扰项 + 句法考点解析。
"""

from __future__ import annotations

import re
from typing import Any

from app.services.dictionary_service import DictionaryService
from app.services.syntax_labels import POS_CN_MAP, describe_dep_role, describe_pos_cn
from app.services.syntax_service import SyntaxService

FALLBACK_BY_POS: dict[str, list[str]] = {
    "NOUN": ["evidence", "pattern", "impact", "strategy", "feature", "context"],
    "VERB": ["maintain", "promote", "reveal", "improve", "observe", "expand"],
    "ADJ": ["crucial", "steady", "distinct", "widespread", "effective", "flexible"],
    "ADV": ["gradually", "closely", "widely", "merely", "directly", "steadily"],
}

GRAMMAR_POOLS: list[tuple[str, set[str], list[str]]] = [
    (
        "介词搭配（连接名词短语构成时间/地点/方式修饰语）",
        {"in", "on", "at", "with", "from", "by", "for", "into", "through", "between", "under", "without", "across", "among", "during"},
        ["through", "within", "between", "without", "across", "during"],
    ),
    (
        "从属/并列连词（引导状语从句或逻辑转折因果关系）",
        {"because", "although", "though", "while", "unless", "since", "whether", "if", "before", "after", "until", "whereas"},
        ["although", "because", "while", "unless", "whether", "whereas"],
    ),
    (
        "关系词与连接代词（引导定语从句或名词性从句）",
        {"which", "that", "who", "whom", "whose", "where", "when", "what"},
        ["which", "that", "where", "whose", "what", "who"],
    ),
    (
        "比较结构与完成/被动助动词",
        {"than", "as", "has", "have", "had", "been", "being"},
        ["than", "as", "have", "has", "been", "had"],
    ),
]

TRIVIAL_CONTENT_WORDS = {"have", "has", "had", "make", "made", "take", "very", "also", "more", "most", "some", "many", "much"}


def _grammar_group_for(word_low: str) -> tuple[str, list[str]] | None:
    for label, members, pool in GRAMMAR_POOLS:
        if word_low in members:
            return label, pool
    return None


class PassageQuizService:
    """自制教材与精读篇章的离线智能完形/语法填空生成服务。"""

    def __init__(self, syntax_service: SyntaxService, dictionary_service: DictionaryService) -> None:
        self.syntax_service = syntax_service
        self.dictionary_service = dictionary_service

    def _tokenize(self, sentences: list[str]) -> list[list[dict[str, str]]]:
        """优先调用本地 spaCy 标注词性与依存关系；模型缺失时回退正则启发式标注。"""
        parsed_rows: list[list[dict[str, str]]] = []
        if self.syntax_service.is_ready():
            nlp = self.syntax_service._get_nlp()
            for doc in nlp.pipe(sentences, batch_size=32):
                root_tok = next((t for t in doc if t.dep_ == "ROOT"), doc[0] if len(doc) else None)
                row: list[dict[str, str]] = []
                for tok in doc:
                    if tok.is_alpha:
                        row.append(
                            {
                                "text": tok.text,
                                "low": tok.text.lower(),
                                "lemma": (tok.lemma_ or tok.text).lower(),
                                "pos": tok.pos_,
                                "dep": tok.dep_,
                                "pos_cn": describe_pos_cn(tok, root_tok) if root_tok is not None else POS_CN_MAP.get(tok.pos_, "核心实词"),
                                "dep_cn": describe_dep_role(tok, root_tok) if root_tok is not None else "句中核心成分",
                            }
                        )
                parsed_rows.append(row)
            return parsed_rows

        for sent in sentences:
            row = []
            for word in re.findall(r"[A-Za-z]+", sent):
                low = word.lower()
                grp = _grammar_group_for(low)
                pos = "ADP" if grp else ("ADV" if low.endswith("ly") and len(low) > 4 else "NOUN")
                row.append(
                    {
                        "text": word,
                        "low": low,
                        "lemma": low,
                        "pos": pos,
                        "dep": "ROOT",
                        "pos_cn": POS_CN_MAP.get(pos, "核心实词"),
                        "dep_cn": "句中核心成分",
                    }
                )
            parsed_rows.append(row)
        return parsed_rows

    def generate(self, sentences: list[dict[str, Any]], mode: str = "vocab") -> dict[str, Any]:
        """按句子索引生成与原文等长的智能题目列表（无合适考点句返回 None 占位）。"""
        quiz_mode = "grammar" if mode == "grammar" else "vocab"
        texts = [str(s.get("text") or "") for s in sentences[:200]]
        tokenized = self._tokenize(texts)

        pos_buckets: dict[str, list[str]] = {"NOUN": [], "VERB": [], "ADJ": [], "ADV": []}
        for row in tokenized:
            for tok in row:
                if tok["pos"] in pos_buckets and len(tok["low"]) >= 4 and tok["low"] not in TRIVIAL_CONTENT_WORDS:
                    if tok["low"] not in [w.lower() for w in pos_buckets[tok["pos"]]]:
                        pos_buckets[tok["pos"]].append(tok["low"])

        questions: list[dict[str, Any] | None] = []
        for idx, (sent_text, row) in enumerate(zip(texts, tokenized)):
            if quiz_mode == "grammar":
                questions.append(self._build_grammar_item(idx, sent_text, row))
            else:
                questions.append(self._build_vocab_item(idx, sent_text, row, pos_buckets))

        return {"mode": quiz_mode, "questions": questions}

    def _build_vocab_item(
        self, idx: int, sent_text: str, row: list[dict[str, str]], pos_buckets: dict[str, list[str]]
    ) -> dict[str, Any] | None:
        candidates = [
            t
            for t in row
            if t["pos"] in {"VERB", "NOUN", "ADJ", "ADV"}
            and len(t["low"]) >= 4
            and t["low"] not in TRIVIAL_CONTENT_WORDS
        ]
        if not candidates:
            return None

        chosen = candidates[0]
        chosen_hit: dict[str, Any] = {}
        best_score = -1
        for tok in candidates:
            hit = self.dictionary_service.lookup(tok["lemma"])
            if not hit.get("found"):
                hit = self.dictionary_service.lookup(tok["low"])
            score = len(tok["low"]) + (10 if hit.get("found") else 0) + (6 if hit.get("tag") else 0)
            if score > best_score:
                best_score = score
                chosen = tok
                chosen_hit = hit

        answer = chosen["text"]
        ans_low = chosen["low"]
        pool = [w for w in pos_buckets.get(chosen["pos"], []) if w.lower() != ans_low]
        for fb in FALLBACK_BY_POS.get(chosen["pos"], FALLBACK_BY_POS["NOUN"]):
            if fb.lower() != ans_low and fb.lower() not in [p.lower() for p in pool]:
                pool.append(fb)

        distractors = pool[:3]
        if answer[:1].isupper():
            distractors = [d.capitalize() for d in distractors]
        options = list(distractors)
        options.insert((len(answer) + idx) % (len(options) + 1), answer)

        prompt = re.sub(rf"\b{re.escape(answer)}\b", "____", sent_text, count=1)
        pos_cn = chosen.get("pos_cn") or POS_CN_MAP.get(chosen["pos"], "核心实词")
        dep_cn = chosen.get("dep_cn") or "句中核心成分"
        meaning = str(chosen_hit.get("meaning") or "").strip()
        analysis = f"词性：{pos_cn}（在句中作{dep_cn}）"
        if meaning:
            analysis += f" · 词义：{meaning}"

        return {
            "prompt": prompt,
            "answer": answer,
            "lemma": str(chosen_hit.get("word") or chosen["lemma"]),
            "phonetic": str(chosen_hit.get("phonetic") or ""),
            "meaning": meaning or f"{pos_cn}（完形实词）",
            "options": options,
            "analysis": analysis,
        }

    def _build_grammar_item(
        self, idx: int, sent_text: str, row: list[dict[str, str]]
    ) -> dict[str, Any] | None:
        target_tok: dict[str, str] | None = None
        group_info: tuple[str, list[str]] | None = None
        for tok in row:
            grp = _grammar_group_for(tok["low"])
            if grp is not None:
                target_tok = tok
                group_info = grp
                if tok["pos"] in {"SCONJ", "ADP"}:
                    break
        if target_tok is None or group_info is None:
            return None

        label, pool = group_info
        answer = target_tok["text"]
        ans_low = target_tok["low"]
        distractors = [w for w in pool if w.lower() != ans_low][:3]
        if answer[:1].isupper():
            distractors = [d.capitalize() for d in distractors]
        options = list(distractors)
        options.insert((len(answer) + idx) % (len(options) + 1), answer)
        prompt = re.sub(rf"\b{re.escape(answer)}\b", "____", sent_text, count=1)
        pos_cn = target_tok.get("pos_cn") or POS_CN_MAP.get(target_tok["pos"], "语法功能词")

        return {
            "prompt": prompt,
            "answer": answer,
            "lemma": ans_low,
            "phonetic": "",
            "meaning": f"{pos_cn} · {label}",
            "options": options,
            "analysis": f"语法考点：{label}（原词：{answer}，词性：{pos_cn}）。",
        }
