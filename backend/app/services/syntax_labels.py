"""英语词法、依存句法标签映射及句型/语法知识点规则表。"""

from __future__ import annotations

from typing import Any

POS_CN_MAP: dict[str, str] = {
    "NOUN": "名词",
    "PROPN": "专有名词",
    "PRON": "代词",
    "VERB": "动词",
    "AUX": "助动词",
    "ADJ": "形容词",
    "ADV": "副词",
    "ADP": "介词",
    "DET": "限定词/冠词",
    "CCONJ": "并列连词",
    "SCONJ": "从属连词",
    "NUM": "数词",
    "PART": "小品词",
    "INTJ": "感叹词",
}

TAG_MORPH_MAP: dict[str, str] = {
    "DT": "冠词/限定词",
    "NN": "单数可数/不可数名词",
    "NNS": "复数名词",
    "NNP": "专有名词单数",
    "NNPS": "专有名词复数",
    "PRP": "人称代词",
    "PRP$": "物主代词",
    "WP": "关系/疑问代词",
    "WP$": "所有格关系代词",
    "WDT": "关系/疑问限定词",
    "WRB": "关系/疑问副词",
    "VB": "动词原形",
    "VBD": "动词过去式",
    "VBG": "现在分词 / 动名词 (-ing)",
    "VBN": "过去分词 (-ed)",
    "VBP": "一般现在时（非三单）",
    "VBZ": "一般现在时（第三人称单数）",
    "MD": "情态动词",
    "JJ": "形容词原级",
    "JJR": "形容词比较级",
    "JJS": "形容词最高级",
    "RB": "副词原级",
    "RBR": "副词比较级",
    "RBS": "副词最高级",
    "TO": "不定式标志 / 介词 to",
    "EX": "存现引导词 there",
}

REL_WORDS = {"who", "whom", "whose", "which", "that", "where", "when", "why"}


def describe_pos_cn(tok: Any, root_tok: Any) -> str:
    """结合上下文细分中文词性（如区分系动词、助动词、关系代词、冠词）。"""
    low = tok.text.lower()
    if tok.tag_ == "DT" and low in ("a", "an", "the"):
        return "冠词"
    if tok.tag_ in ("WP", "WP$", "WDT") and tok.head.dep_ == "relcl":
        return "关系代词"
    if tok.tag_ == "WRB" and tok.head.dep_ == "relcl":
        return "关系副词"
    if tok.pos_ == "AUX":
        if tok == root_tok or any(c.dep_ in ("attr", "acomp") for c in tok.children):
            return "系动词"
        if tok.tag_ == "MD":
            return "情态动词"
        return "助动词"
    return POS_CN_MAP.get(tok.pos_, "其他")


def describe_dep_role(tok: Any, root_tok: Any) -> str:
    """将 spaCy 依存关系转换为符合中国英语教学体系的句子成分名称。"""
    in_main = tok.head == root_tok or tok == root_tok
    prefix = "" if in_main else "从句"
    dep = tok.dep_
    if tok == root_tok:
        if tok.pos_ == "AUX" or any(c.dep_ in ("attr", "acomp") for c in tok.children):
            return "主句系动词"
        return "主句核心谓语"
    if dep in ("nsubj", "nsubjpass"):
        if tok.text.lower() in REL_WORDS and tok.head.dep_ == "relcl":
            return "关系代词（作从句主语）"
        return "主语中心词" if tok.head == root_tok else "从句主语"
    if dep == "expl":
        return "形式主语 / 引导词"
    if dep in ("aux", "auxpass"):
        return f"{prefix}谓语助动词"
    if dep == "dobj":
        if tok.text.lower() in REL_WORDS and tok.head.dep_ == "relcl":
            return "关系代词（作从句宾语）"
        return "主句直接宾语" if tok.head == root_tok else "从句宾语"
    if dep == "dative":
        return f"{prefix}间接宾语"
    if dep in ("attr", "acomp"):
        return "表语中心词" if tok.head == root_tok else "从句表语"
    if dep == "oprd":
        return "宾语补足语"
    if dep == "pobj":
        return "介词宾语"
    if dep == "prep":
        return "介词（引导介词短语）"
    if dep == "det":
        return "限定词"
    if dep in ("amod", "compound", "poss", "nummod"):
        return "定语"
    if dep == "relcl":
        return "定语从句谓语"
    if dep in ("ccomp", "xcomp"):
        return "宾语/补语从句谓语"
    if dep in ("csubj", "csubjpass"):
        return "主语从句谓语"
    if dep == "advcl":
        return "状语从句谓语"
    if dep == "acl":
        return "后置定语 / 同位语核心"
    if dep == "mark":
        return "从句引导词"
    if dep in ("advmod", "npadvmod"):
        return "状语"
    if dep == "cc":
        return "并列连词"
    if dep == "conj":
        return "并列成分"
    if dep == "appos":
        return "同位语"
    return "修饰/辅助成分"


def detect_sentence_pattern(root_tok: Any) -> tuple[str, str]:
    """基于主句核心谓语及其直接子依存识别英语五大基本句型（及存现句）。"""
    child_deps = {c.dep_ for c in root_tok.children}
    if "expl" in child_deps and any(c.text.lower() == "there" for c in root_tok.children):
        return "There be", "There be 存现句"
    if root_tok.pos_ == "AUX" or "attr" in child_deps or "acomp" in child_deps:
        return "SVC", "主系表（SVC）"
    if "dative" in child_deps and ("dobj" in child_deps or "ccomp" in child_deps):
        return "SVOO", "主谓双宾（SVOO）"
    if ("dobj" in child_deps and ("oprd" in child_deps or "xcomp" in child_deps)) or (
        "xcomp" in child_deps and root_tok.lemma_.lower() in ("make", "keep", "find", "consider", "leave", "render")
    ):
        return "SVOC", "主谓宾补（SVOC）"
    if "dobj" in child_deps or "ccomp" in child_deps or "nsubjpass" in child_deps:
        return "SVO", "主谓宾（SVO）"
    return "SV", "主谓（SV）"


def detect_grammar_points(sent_span: Any, root_tok: Any, clauses: list[dict[str, str]]) -> list[str]:
    """扫描单句的时态、语态、从句、非谓语及特殊句式并生成中文语法要点提示。"""
    points: list[str] = []
    tokens = [t for t in sent_span if not t.is_space]

    # 1. 时态与被动语态检测
    has_have = any(t.lemma_.lower() == "have" and t.dep_ == "aux" for t in tokens)
    has_be_prog = any(t.lemma_.lower() == "be" and t.dep_ == "aux" for t in tokens) and any(
        t.tag_ == "VBG" for t in tokens
    )
    has_will = any(t.text.lower() in ("will", "shall") and t.dep_ == "aux" for t in tokens)
    has_past_perf = any(t.text.lower() == "had" and t.dep_ == "aux" for t in tokens)
    has_passive = any(t.dep_ == "auxpass" for t in tokens)

    if has_past_perf:
        points.append("过去完成时（had + 过去分词，表示“过去的过去”）")
    elif has_have and has_be_prog:
        points.append("完成进行时（have/has been + doing，强调动作持续至今）")
    elif has_have:
        points.append("现在完成时（have/has + 过去分词，连接过去与现在）")
    if has_be_prog and not has_have:
        points.append("进行时态（be + 现在分词 -ing，表示正在发生或现阶段趋势）")
    if has_will:
        points.append("一般将来时（will + 动词原形）")
    if root_tok.tag_ in ("VBP", "VBZ") and not has_have and not has_be_prog:
        points.append("主句采用一般现在时（注意主谓单复数一致）")
    elif root_tok.tag_ == "VBD":
        points.append("主句采用一般过去时")
    if has_passive:
        points.append("被动语态（be + 过去分词，学术与客观表达高频结构）")

    # 2. 从句与非谓语汇总
    for cl in clauses:
        points.append(f"{cl['kind']}：{cl['explanation']}")

    # 3. 形式主语 It 与部分倒装
    if tokens and tokens[0].text.lower() == "it" and any(
        c.dep_ in ("ccomp", "csubj", "xcomp", "advcl") for c in root_tok.children
    ):
        points.append("It 形式主语结构（真正主语后置为不定式或从句，避免头重脚轻）")

    subj_idx = next((i for i, t in enumerate(tokens) if t.dep_ in ("nsubj", "nsubjpass") and t.head == root_tok), -1)
    aux_idx = next((i for i, t in enumerate(tokens) if t.dep_ in ("aux", "auxpass") and t.head == root_tok), -1)
    if 0 <= aux_idx < subj_idx and tokens[-1].text != "?":
        points.append("部分倒装句式（否定词或 Only + 状语置于句首，助动词提前至主语前）")

    if any(t.dep_ == "prep" for t in tokens):
        points.append("含介词短语作定语或状语（阅读长难句时可先用括号剥离介词短语）")

    return points[:8]
