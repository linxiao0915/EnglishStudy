"""基于本地 spaCy + 77 万词 ECDICT 的英语词法与长难句句法结构精析服务。

实现能力：
1. 整段输入自动分句，输出逐词词法表（原形、音标、词性、词形特征、中文释义、柯林斯星级、句中成分）；
2. 彩色句子成分切块（主语、谓语/系动词、宾语/表语/补语、定语从句、名词性从句、状语从句、非谓语、介词短语）；
3. 长难句分层剥离（原句 -> 剥离从句与后置修饰 -> 最小核心主干）及五大基本句型识别；
4. 交互式层次句法结构树构建；
5. 个人长难句收藏库（按档案隔离持久化至 saved_sentences 表）。
"""

from __future__ import annotations

import sqlite3
import warnings
from pathlib import Path
from typing import Any

from app.db.database import Database
from app.services.dictionary_service import DictionaryService, format_tags
from app.services.profile_service import utc_now_iso
from app.services.syntax_labels import (
    REL_WORDS,
    TAG_MORPH_MAP,
    describe_dep_role,
    describe_pos_cn,
    detect_grammar_points,
    detect_sentence_pattern,
)


def _span_text(tokens: list[Any]) -> str:
    """将一组按原序排列的 spaCy Token 还原为自然带空格字符串。"""
    if not tokens:
        return ""
    out: list[str] = []
    for idx, t in enumerate(tokens):
        out.append(t.text)
        if idx < len(tokens) - 1 and t.whitespace_:
            out.append(" ")
    return "".join(out).strip()


class SyntaxService:
    """离线英语词法与长难句句法精析领域服务。"""

    def __init__(self, db: Database, dictionary: DictionaryService, models_dir: Path) -> None:
        self.db = db
        self.dictionary = dictionary
        self.models_dir = models_dir
        self._nlp: Any = None

    def _model_dir(self) -> Path | None:
        """定位本地 data/models/spacy/en_core_web_sm 模型目录。"""
        p = self.models_dir / "spacy" / "en_core_web_sm"
        return p if (p / "config.cfg").is_file() else None

    def is_ready(self) -> bool:
        """返回本地 spaCy 英语句法模型是否已就绪。"""
        return self._model_dir() is not None

    def _get_nlp(self) -> Any:
        """懒加载本地 spaCy 句法模型（禁用 NER 提升 3 倍解析速度）。"""
        if self._nlp is not None:
            return self._nlp
        model_dir = self._model_dir()
        if model_dir is None:
            raise RuntimeError("本地 spaCy 英语句法模型未就绪，请运行 python scripts/download_offline_models.py")
        import spacy

        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=r".*\[W095\].*")
            self._nlp = spacy.load(str(model_dir), disable=["ner"])
        return self._nlp

    def _batch_lookup_words(self, words: set[str]) -> dict[str, dict[str, Any]]:
        """批量查询 77 万词 ECDICT（单次连接补齐全部单词音标、释义、星级与考纲标签）。"""
        result: dict[str, dict[str, Any]] = {}
        clean_words = sorted({w.lower() for w in words if w and w.isascii()})
        if not clean_words:
            return result

        ecdict_path = self.dictionary._ecdict_path()
        if ecdict_path is not None:
            uri = f"file:{ecdict_path.as_posix()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=5.0)
            conn.row_factory = sqlite3.Row
            try:
                for i in range(0, len(clean_words), 400):
                    batch = clean_words[i : i + 400]
                    binds = ",".join("?" for _ in batch)
                    rows = conn.execute(
                        f"SELECT word, phonetic, translation, collins, tag FROM entries WHERE word COLLATE NOCASE IN ({binds})",
                        batch,
                    ).fetchall()
                    for r in rows:
                        raw_tr = str(r["translation"] or "").replace("\\n", "\n").strip()
                        first_line = next((ln.strip() for ln in raw_tr.splitlines() if ln.strip()), "")
                        ph = str(r["phonetic"] or "").strip()
                        result[str(r["word"]).lower()] = {
                            "phonetic": f"/{ph}/" if ph and not ph.startswith("/") else ph,
                            "meaning": first_line[:90],
                            "collins": int(r["collins"] or 0),
                            "tag": format_tags(str(r["tag"] or "")),
                        }
            finally:
                conn.close()
        return result

    def analyze_text(self, text: str) -> dict[str, Any]:
        """对输入的一段英文进行逐句词法、成分着色、主干提取、从句拆解与结构树生成。"""
        cleaned = (text or "").strip()
        if not cleaned:
            raise ValueError("请输入需要分析的英文句子或段落。")
        nlp = self._get_nlp()
        doc = nlp(cleaned[:8000])
        sents = [s for s in doc.sents if any(not t.is_punct and not t.is_space for t in s)][:25]
        if not sents:
            raise ValueError("未检测到有效英文句子。")

        query_vocab: set[str] = set()
        for s in sents:
            for t in s:
                if t.is_alpha:
                    query_vocab.add(t.text.lower())
                    query_vocab.add(t.lemma_.lower())
        lex_map = self._batch_lookup_words(query_vocab)

        analyzed = [self._analyze_sentence(idx + 1, s, lex_map) for idx, s in enumerate(sents)]
        return {"sentence_count": len(analyzed), "sentences": analyzed}

    def _analyze_sentence(
        self, order: int, sent: Any, lex_map: dict[str, dict[str, Any]]
    ) -> dict[str, Any]:
        """单句完整多维精析。"""
        root = sent.root
        toks = [t for t in sent if not t.is_space]
        pattern_code, pattern_name = detect_sentence_pattern(root)
        clauses, clause_tok_map = self._extract_clauses(sent, root)
        chunks = self._build_colored_chunks(toks, root, clause_tok_map)
        layers = self._build_layers(toks, root, clause_tok_map)
        tree = self._build_syntax_tree(toks, root)
        grammar_points = detect_grammar_points(sent, root, clauses)

        lexical_rows: list[dict[str, Any]] = []
        for t in toks:
            if t.is_punct:
                continue
            info = lex_map.get(t.text.lower()) or lex_map.get(t.lemma_.lower()) or {}
            is_content = t.pos_ in ("NOUN", "VERB", "ADJ", "ADV", "PROPN") and len(t.lemma_) >= 3
            lexical_rows.append(
                {
                    "word": t.text,
                    "lemma": t.lemma_.lower(),
                    "phonetic": info.get("phonetic", ""),
                    "pos_cn": describe_pos_cn(t, root),
                    "morph_cn": TAG_MORPH_MAP.get(t.tag_, t.tag_),
                    "role_cn": describe_dep_role(t, root),
                    "meaning": info.get("meaning", ""),
                    "collins": info.get("collins", 0),
                    "exam_tag": info.get("tag", ""),
                    "head_word": t.head.text if t != root else "ROOT",
                    "collectible": is_content,
                }
            )

        return {
            "order": order,
            "text": sent.text.strip(),
            "word_count": sum(1 for t in toks if not t.is_punct),
            "pattern_code": pattern_code,
            "pattern_name": pattern_name,
            "layers": layers,
            "chunks": chunks,
            "clauses": clauses,
            "grammar_points": grammar_points,
            "tree": tree,
            "tokens": lexical_rows,
        }

    def _extract_clauses(self, sent: Any, root: Any) -> tuple[list[dict[str, str]], dict[int, tuple[str, str]]]:
        """识别定语从句、名词性从句、状语从句及非谓语短语，并标记每个 Token 所属子句角色。"""
        clauses: list[dict[str, str]] = []
        tok_role: dict[int, tuple[str, str]] = {}

        for t in sent:
            if t == root or t.is_punct or t.is_space:
                continue
            sub = sorted(list(t.subtree), key=lambda x: x.i)
            text = _span_text(sub)
            if t.dep_ == "relcl":
                rel_w = next((c.text for c in sub if c.text.lower() in REL_WORDS), "省略关系词")
                label = f"定语从句（修饰 {t.head.text}）"
                clauses.append({
                    "kind": "定语从句",
                    "text": text,
                    "connector": rel_w,
                    "explanation": f"由 {rel_w} 引导，后置修饰先行词「{t.head.text}」",
                })
                for st in sub:
                    tok_role.setdefault(st.i, ("rel_clause", label))
            elif t.dep_ in ("ccomp", "csubj", "csubjpass") or (t.dep_ == "acl" and any(c.dep_ == "mark" and c.text.lower() == "that" for c in t.children)):
                kind_name = "同位语从句" if t.dep_ == "acl" else ("主语从句" if "subj" in t.dep_ else "宾语/表语从句")
                conn_w = next((c.text for c in t.children if c.dep_ in ("mark", "dobj", "nsubj") and c.tag_.startswith("W") or c.text.lower() in ("that", "whether", "if")), "that/省略")
                clauses.append({
                    "kind": f"名词性从句（{kind_name}）",
                    "text": text,
                    "connector": conn_w,
                    "explanation": f"在句中充当名词性成分（{kind_name}）",
                })
                for st in sub:
                    tok_role.setdefault(st.i, ("noun_clause", kind_name))
            elif t.dep_ == "advcl":
                mark = next((c.text for c in t.children if c.dep_ in ("mark", "advmod")), "")
                if not mark and t.tag_ in ("VBG", "VBN") or any(c.tag_ == "TO" for c in t.children):
                    nf_label = "不定式目的/结果状语" if any(c.tag_ == "TO" for c in t.children) else "分词作状语"
                    clauses.append({
                        "kind": "非谓语动词短语",
                        "text": text,
                        "connector": t.text,
                        "explanation": f"{nf_label}（逻辑主语通常为主句主语）",
                    })
                    for st in sub:
                        tok_role.setdefault(st.i, ("nonfinite", nf_label))
                else:
                    clauses.append({
                        "kind": "状语从句",
                        "text": text,
                        "connector": mark or "连词",
                        "explanation": f"由 {mark or '从属连词'} 引导，修饰主句动作发生的时间/条件/让步/原因",
                    })
                    for st in sub:
                        tok_role.setdefault(st.i, ("adv_clause", f"状语从句（{mark or '修饰主句'}）"))
            elif t.dep_ in ("acl", "xcomp") and len(sub) >= 2:
                nf_type = "不定式短语" if any(c.tag_ == "TO" for c in t.children) else ("过去分词后置定语" if t.tag_ == "VBN" else "现在分词后置定语")
                clauses.append({
                    "kind": "非谓语动词短语",
                    "text": text,
                    "connector": t.text,
                    "explanation": f"{nf_type}，附着于「{t.head.text}」",
                })
                for st in sub:
                    tok_role.setdefault(st.i, ("nonfinite", nf_type))

        return clauses, tok_role

    def _classify_main_token(self, tok: Any, root: Any, clause_map: dict[int, tuple[str, str]]) -> tuple[str, str]:
        """确定单个 Token 在主句彩色切块视图中的角色与标签。"""
        if tok.i in clause_map:
            return clause_map[tok.i]
        if tok == root or (tok.head == root and tok.dep_ in ("aux", "auxpass", "neg", "prt")):
            v_label = "系动词" if (root.pos_ == "AUX" or any(c.dep_ in ("attr", "acomp") for c in root.children)) else "主句谓语"
            return ("verb", v_label)

        # 向上追溯到 root 的直接子节点，以归入主语团块、宾语/表语团块或介词状语团块
        cur = tok
        while cur.head != root and cur != cur.head:
            if cur.dep_ == "prep" and cur.head.head == root:
                return ("prep_phrase", "介词短语修饰")
            cur = cur.head

        if cur.dep_ in ("nsubj", "nsubjpass", "expl"):
            return ("subject", "主句主语")
        if cur.dep_ in ("attr", "acomp"):
            return ("predicative", "表语")
        if cur.dep_ in ("dobj", "dative", "oprd"):
            return ("object", "宾语/补语")
        if cur.dep_ == "prep":
            return ("prep_phrase", "介词短语状语")
        return ("modifier", "状语/修饰成分")

    def _build_colored_chunks(
        self, toks: list[Any], root: Any, clause_map: dict[int, tuple[str, str]]
    ) -> list[dict[str, str]]:
        """将相邻同角色 Token 合并为连续彩色语法块。"""
        grouped: list[tuple[str, str, list[Any]]] = []
        for t in toks:
            if t.is_punct:
                if grouped:
                    grouped[-1][2].append(t)
                continue
            role, label = self._classify_main_token(t, root, clause_map)
            if grouped and grouped[-1][0] == role and grouped[-1][1] == label:
                grouped[-1][2].append(t)
            else:
                grouped.append((role, label, [t]))
        return [{"role": r, "label": lb, "text": _span_text(ts)} for r, lb, ts in grouped if ts]

    def _build_layers(
        self, toks: list[Any], root: Any, clause_map: dict[int, tuple[str, str]]
    ) -> dict[str, str]:
        """生成三层递进剥离结果：原句 -> 去掉从句/非谓语/介词短语 -> 核心主干。"""
        end_punct = toks[-1].text if toks and toks[-1].is_punct else "."
        removable_roles = {"rel_clause", "adv_clause", "nonfinite", "prep_phrase"}
        mid_toks = [
            t for t in toks
            if not t.is_punct and self._classify_main_token(t, root, clause_map)[0] not in removable_roles
        ]

        # 最小核心主干：仅保留主句主语中心词（含冠词/物主代词）、谓语动词组、宾语/表语中心词
        core_set: set[int] = {root.i}
        for c in root.children:
            if c.dep_ in ("aux", "auxpass", "neg", "prt"):
                core_set.add(c.i)
            elif c.dep_ in ("nsubj", "nsubjpass", "expl", "dobj", "dative", "attr", "acomp", "oprd"):
                core_set.add(c.i)
                for sub_c in c.children:
                    if sub_c.dep_ in ("det", "poss"):
                        core_set.add(sub_c.i)
            elif c.dep_ == "ccomp":
                core_set.add(c.i)
                for sub_c in c.children:
                    if sub_c.dep_ in ("mark", "nsubj", "dobj", "attr", "acomp"):
                        core_set.add(sub_c.i)

        core_toks = [t for t in toks if t.i in core_set]
        mid_str = (_span_text(mid_toks) or _span_text(core_toks)).rstrip(" ,;:") + end_punct
        core_str = (_span_text(core_toks) or root.text).rstrip(" ,;:") + end_punct
        return {
            "original": _span_text(toks),
            "stripped_modifiers": mid_str,
            "core_skeleton": core_str,
        }

    def _build_syntax_tree(self, toks: list[Any], root: Any) -> dict[str, Any]:
        """构建清晰直观的层次化句法结构树（主语分支 / 谓语分支 / 宾表补分支 / 状语从句分支）。"""
        children_nodes: list[dict[str, Any]] = []

        # 1. 主语分支
        subjs = [c for c in root.children if c.dep_ in ("nsubj", "nsubjpass", "expl", "csubj")]
        for s in subjs:
            s_kids: list[dict[str, Any]] = []
            for sc in sorted(s.children, key=lambda x: x.i):
                if sc.is_punct:
                    continue
                if sc.dep_ == "relcl":
                    rc_kids = [
                        {"label": describe_dep_role(rcc, root), "text": _span_text(sorted(list(rcc.subtree), key=lambda x: x.i)), "children": []}
                        for rcc in sorted(sc.children, key=lambda x: x.i)
                        if not rcc.is_punct and rcc.dep_ != "aux"
                    ]
                    verb_grp = _span_text([t for t in sorted([sc] + [c for c in sc.children if c.dep_ in ("aux", "auxpass", "neg")], key=lambda x: x.i)])
                    rc_kids.insert(1 if rc_kids else 0, {"label": "从句谓语", "text": verb_grp, "children": []})
                    s_kids.append({"label": "定语从句", "text": _span_text(sorted(list(sc.subtree), key=lambda x: x.i)), "children": rc_kids})
                else:
                    s_kids.append({"label": describe_dep_role(sc, root), "text": _span_text(sorted(list(sc.subtree), key=lambda x: x.i)), "children": []})
            s_kids.append({"label": "中心词", "text": s.text, "children": []})
            s_kids.sort(key=lambda n: 1 if n["label"] == "定语从句" else 0)
            children_nodes.append({
                "label": "主语部分",
                "text": _span_text(sorted(list(s.subtree), key=lambda x: x.i)),
                "children": s_kids,
            })

        # 2. 谓语/系动词分支
        verb_toks = sorted(
            [root] + [c for c in root.children if c.dep_ in ("aux", "auxpass", "neg", "prt")],
            key=lambda x: x.i,
        )
        v_title = "系动词" if (root.pos_ == "AUX" or any(c.dep_ in ("attr", "acomp") for c in root.children)) else "谓语动词组"
        children_nodes.append({"label": v_title, "text": _span_text(verb_toks), "children": []})

        # 3. 宾语 / 表语 / 补语 / 状语分支
        for c in sorted(root.children, key=lambda x: x.i):
            if c.is_punct or c in subjs or c in verb_toks:
                continue
            sub_txt = _span_text(sorted(list(c.subtree), key=lambda x: x.i))
            if c.dep_ in ("attr", "acomp"):
                role_lbl = "表语部分"
            elif c.dep_ in ("dobj", "dative", "ccomp"):
                role_lbl = "宾语部分"
            elif c.dep_ in ("oprd", "xcomp"):
                role_lbl = "补足语部分"
            elif c.dep_ == "advcl":
                role_lbl = "状语从句"
            elif c.dep_ == "prep":
                role_lbl = "介词短语状语"
            else:
                role_lbl = "修饰状语"
            children_nodes.append({"label": role_lbl, "text": sub_txt, "children": []})

        return {"label": "完整句子", "text": _span_text(toks), "children": children_nodes}

    def list_saved_sentences(self, profile_id: str) -> list[dict[str, Any]]:
        """列出指定档案收藏的全部长难句。"""
        with self.db.transaction() as conn:
            rows = conn.execute(
                "SELECT * FROM saved_sentences WHERE profile_id = ? ORDER BY id DESC",
                (profile_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_sentence(
        self,
        profile_id: str,
        sentence_text: str,
        pattern_name: str = "",
        skeleton_text: str = "",
        note: str = "",
        source_title: str = "",
    ) -> dict[str, Any]:
        """幂等收藏一条长难句到当前档案个人句库。"""
        cleaned = " ".join((sentence_text or "").strip().split())
        if len(cleaned) < 3:
            raise ValueError("句子内容过短。")
        now = utc_now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO saved_sentences
                    (profile_id, sentence_text, pattern_name, skeleton_text, note, source_title, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile_id, sentence_text) DO UPDATE SET
                    pattern_name = CASE WHEN excluded.pattern_name != '' THEN excluded.pattern_name ELSE saved_sentences.pattern_name END,
                    skeleton_text = CASE WHEN excluded.skeleton_text != '' THEN excluded.skeleton_text ELSE saved_sentences.skeleton_text END,
                    note = CASE WHEN excluded.note != '' THEN excluded.note ELSE saved_sentences.note END
                """,
                (profile_id, cleaned[:1500], pattern_name[:80], skeleton_text[:1000], note[:600], source_title[:160], now),
            )
            row = conn.execute(
                "SELECT * FROM saved_sentences WHERE profile_id = ? AND sentence_text = ?",
                (profile_id, cleaned[:1500]),
            ).fetchone()
        return dict(row)

    def delete_saved_sentence(self, profile_id: str, saved_id: int) -> bool:
        """删除当前档案下收藏的一条长难句。"""
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM saved_sentences WHERE id = ? AND profile_id = ?",
                (saved_id, profile_id),
            )
        return cur.rowcount > 0
