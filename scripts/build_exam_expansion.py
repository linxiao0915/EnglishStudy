"""四六级 / 雅思 / 托福体系化语法、精读与精听课程扩容脚本。

功能说明：
- 按学段（cet4 / cet6 / ielts / toefl）与模块（grammar / reading / listening）批量生成体系化真题级课程包；
- 默认采用安全幂等策略：跳过已存在课包，避免触发 LessonService 同版本修改保护（409 Conflict）；
- 可通过 `--stage`、`--module`、`--dry-run`、`--force` 灵活控制扩容范围。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _g_item(
    item_id: str,
    prompt: str,
    rule_title: str,
    explanation: str,
    examples: list[tuple[str, str, str]],
    question: str,
    options: list[tuple[str, str]],
    correct: str,
    analysis: str,
    formula: str = "",
    pitfall: str = "",
    chunks: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """构造单道语法微课与即时小测条目。"""
    item: dict[str, Any] = {
        "id": item_id,
        "type": "grammar_lesson",
        "prompt": prompt,
        "rule_title": rule_title,
        "explanation": explanation,
        "examples": [{"en": en, "cn": cn, "note": note} for en, cn, note in examples],
        "question": question,
        "options": [{"id": oid, "text": txt} for oid, txt in options],
        "correct_option": correct,
        "analysis": analysis,
    }
    if formula:
        item["formula"] = formula
    if pitfall:
        item["pitfall"] = pitfall
    if chunks:
        item["chunks"] = chunks
    return item


def _q(
    qid: str,
    category: str,
    stem: str,
    options: list[tuple[str, str]],
    correct: str,
    evidence_id: str,
    analysis: str,
) -> dict[str, Any]:
    """构造单道绑定原文证据句的阅读理解题。"""
    return {
        "id": qid,
        "category": category,
        "stem": stem,
        "options": [{"id": k, "text": v} for k, v in options],
        "correct_option": correct,
        "evidence_sentence_id": evidence_id,
        "analysis": analysis,
    }


def _rc_item(
    item_id: str,
    prompt: str,
    time_limit_sec: int,
    sentences: list[tuple[str, str, str]],
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    """构造限时阅读理解实战条目。"""
    return {
        "id": item_id,
        "type": "reading_comprehension",
        "prompt": prompt,
        "time_limit_sec": time_limit_sec,
        "tts_text": " ".join(en for _, en, _ in sentences),
        "sentences": [{"id": sid, "text": en, "translation": cn} for sid, en, cn in sentences],
        "rc_questions": questions,
    }


def _passage_item(
    item_id: str,
    prompt: str,
    sentences: list[tuple[str, str]],
    key_words: list[tuple[str, str, str, str]],
) -> dict[str, Any]:
    """构造三阶精听与任意词点读条目。"""
    return {
        "id": item_id,
        "type": "passage_tap_word",
        "prompt": prompt,
        "tts_text": " ".join(en for en, _ in sentences),
        "sentences": [
            {"id": f"{item_id}-s{i + 1}", "text": en, "translation": cn}
            for i, (en, cn) in enumerate(sentences)
        ],
        "key_words": [
            {"word": w, "phonetic": ph, "meaning": m, "source_sentence": src}
            for w, ph, m, src in key_words
        ],
    }


def _dictation_item(
    item_id: str,
    prompt: str,
    answer_text: str,
    translation: str,
    vocab: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """构造逐词槽听写条目。"""
    return {
        "id": item_id,
        "type": "dictation",
        "prompt": prompt,
        "tts_text": answer_text,
        "answer_text": answer_text,
        "translation": translation,
        "vocab": [
            {"word": w, "phonetic": ph, "meaning": m, "source_sentence": answer_text}
            for w, ph, m in (vocab or [])
        ],
    }


EXAM_EXPANSION_PACKS: list[dict[str, Any]] = [
    # ==================== 1. 语法扩容（8 单元：CET4 / CET6 / IELTS / TOEFL 各 2 单元） ====================
    {
        "id": "cet4-grammar-07",
        "version": "1.0.0",
        "stage": "cet4",
        "module": "grammar",
        "book": "四级核心语法与翻译句型",
        "unit_order": 7,
        "title": "四级语法 Unit 7：非谓语动词（doing / done / to do）核心区分",
        "subtitle": "主动进行 / 被动完成 / 目的将来 · 翻译提分必考结构",
        "items": [
            _g_item(
                "c4g7-1",
                "区分现在分词 doing 与过去分词 done 作定语/状语的逻辑主语关系",
                "非谓语动词的逻辑主语主动与被动判定",
                "先找非谓语动词对应的逻辑主语（通常是主句主语或被修饰名词）：主动关系用 doing，被动关系用 done，表目的或尚未发生用 to do。",
                [
                    ("Driven by curiosity, the students designed a low-cost sensor.", "在好奇心驱使下，学生们设计了一款低成本传感器。", "students 与 drive 为被动关系 → Driven"),
                    ("Facing tight deadlines, teams must prioritize core tasks.", "面对紧迫的截止日期，团队必须优先处理核心任务。", "teams 与 face 为主动关系 → Facing"),
                ],
                "选出正确非谓语形式：___ in 1998, the community library now serves over 40,000 readers.",
                [("Founding", "Founding"), ("Founded", "Founded"), ("To found", "To found")],
                "Founded",
                "主句主语 the community library 与 found（建立）构成被动关系且动作已完成，故用过去分词 Founded。",
                formula="Done (被动/完成) / Doing (主动/伴随), 主语 + 谓语",
                pitfall="看到句首逗号先锁定主句主语，切勿把中文“建于1998年”直译成 Founding！",
                chunks=[
                    {"text": "Founded in 1998,", "role": "modifier", "label": "过去分词短语作时间/背景状语"},
                    {"text": "the community library", "role": "subject", "label": "主句主语"},
                    {"text": "now serves", "role": "verb", "label": "主句谓语"},
                    {"text": "over 40,000 readers.", "role": "clause", "label": "宾语"},
                ],
            ),
            _g_item(
                "c4g7-2",
                "掌握 with 复合结构在四级汉译英中的简洁用法",
                "with + 宾语 + 非谓语（doing / done / to do）",
                "with 复合结构可代替冗长的状语从句，表示伴随状态或原因：宾语主动做用 doing，被做用 done，将要做用 to do。",
                [
                    ("With renewable energy expanding rapidly, coal consumption is declining.", "随着可再生能源迅速扩张，煤炭消费正在下降。", "energy 主动扩张 → expanding"),
                    ("With all data verified, the report was published immediately.", "所有数据核实完毕后，报告立即发布。", "data 被核实 → verified"),
                ],
                "选出正确填空：With so many assignments ___ this week, Li Hua made a detailed timetable.",
                [("finished", "finished"), ("to finish", "to finish"), ("finishing", "finishing")],
                "to finish",
                "由语境“制定详细时间表”可知作业尚未完成（将要完成），故用不定式 to finish。",
                formula="With + 宾语 + to do（尚未完成）/ doing（正在进行）/ done（已完成/被动）",
                pitfall="在 with 结构中，不定式 to finish 虽与 assignments 是逻辑动宾关系，仍习惯用主动形式表被动意义。",
            ),
        ],
    },
    {
        "id": "cet4-grammar-08",
        "version": "1.0.0",
        "stage": "cet4",
        "module": "grammar",
        "book": "四级核心语法与翻译句型",
        "unit_order": 8,
        "title": "四级语法 Unit 8：虚拟语气与情态动词推测",
        "subtitle": "if 非真实条件句 · suggest/insist 虚拟 · must/could have done",
        "items": [
            _g_item(
                "c4g8-1",
                "掌握建议、要求、命令类动词后的 (should) + 动词原形虚拟结构",
                "suggest / recommend / demand / insist + that + 主语 + (should) do",
                "表达“建议、要求、命令、坚持要”时，宾语从句或主语从句使用 (should) + 动词原形，不受主句时态和主语单复数影响。",
                [
                    ("The committee recommended that every applicant submit a brief portfolio.", "委员会建议每位申请人提交一份简短作品集。", "submit 省略了 should，不加 -s"),
                    ("It is essential that students develop independent study habits.", "学生养成独立学习习惯至关重要。", "It is essential that + 动词原形"),
                ],
                "选出正确填空：The doctor suggested that he ___ more water and rest for two days.",
                [("drinks", "drinks"), ("drink", "drink"), ("drank", "drank")],
                "drink",
                "suggest 表示“建议”时，从句谓语用 (should) + 动词原形 drink，即使主语为第三人称单数 he 也不加 -s。",
                formula="suggest / insist / advise / require + that + S + (should) + V原形",
                pitfall="当 suggest 意为“表明、暗示”时（如 Data suggest that...）不用虚拟，按正常时态！",
            ),
            _g_item(
                "c4g8-2",
                "区分情态动词 + have done 对过去事实的推测与遗憾",
                "must / might / should / could + have done",
                "must have done 表示对过去很有把握的肯定推测；should have done 表示本该做而未做的遗憾；can't have done 表示过去不可能。",
                [
                    ("The streets are wet; it must have rained heavily last night.", "街道湿漉漉的，昨晚一定下过一场大雨。", "must have rained 对过去肯定推测"),
                    ("You should have backed up the files before updating the system.", "你升级系统前本该备份文件的。", "should have done 本该做却没做"),
                ],
                "选出最恰当的情态动词：She missed the early train, so she ___ arrived at the station on time.",
                [("must have", "must have"), ("can't have", "can't have"), ("should have", "should have")],
                "can't have",
                "由“错过了早班火车”可推断“过去不可能按时到达”，否定推测用 can't have arrived。",
                formula="肯定推测 must have done · 否定推测 can't have done · 责备遗憾 should have done",
                pitfall="对过去情况的否定推测不用 mustn't have done，必须用 can't / couldn't have done。",
            ),
        ],
    },
    {
        "id": "cet6-grammar-11",
        "version": "1.0.0",
        "stage": "cet6",
        "module": "grammar",
        "book": "四六级 / 雅思托福语法与长难句 10 讲",
        "unit_order": 11,
        "title": "六级语法 Unit 11：学术倒装句与 It 强调句型",
        "subtitle": "否定词前置部分倒装 · Only + 状语倒装 · It is...that 精准识别",
        "items": [
            _g_item(
                "c6g11-1",
                "掌握否定副词及 Only + 状语置于句首时的部分倒装规则",
                "Not only / Rarely / Seldom / Only + 状语 + 助动词 + 主语 + 动词",
                "六级写作与阅读高频强调结构：将否定词（not only, never, rarely, little）或 only + 介词短语/状语从句提前到句首时，主句必须采用部分倒装（把助动词/情态动词/be 提到主语之前）。",
                [
                    ("Not only does urban transit reduce emissions, but it also eases congestion.", "城市公共交通不仅减少排放，还能缓解拥堵。", "Not only + does + 主语 + 动词原形"),
                    ("Only when empirical data are replicated can a theory gain wide acceptance.", "只有当实证数据可重复时，理论才能获得广泛认可。", "主句 can 提前至 a theory 之前"),
                ],
                "选出正确倒装句式：Only by integrating local knowledge ___ sustainable conservation.",
                [("communities can achieve", "communities can achieve"), ("can communities achieve", "can communities achieve"), ("achieve communities can", "achieve communities can")],
                "can communities achieve",
                "Only + by 介词短语作方式状语置于句首，主句需部分倒装，将情态动词 can 提到主语 communities 前。",
                formula="Only + 状语 + 助动词/情态动词 + 主语 + 谓语动词",
                pitfall="注意：Only 修饰主语（如 Only a few experts know...）时不倒装！",
                chunks=[
                    {"text": "Only by integrating local knowledge", "role": "modifier", "label": "Only + 方式状语前置"},
                    {"text": "can", "role": "verb", "label": "倒装提前的情态动词"},
                    {"text": "communities", "role": "subject", "label": "主句主语"},
                    {"text": "achieve sustainable conservation.", "role": "clause", "label": "谓语动词及宾语"},
                ],
            ),
            _g_item(
                "c6g11-2",
                "快速鉴别 It is/was...that 强调句与 It 形式主语从句",
                "强调句还原检验法：去掉 It is/was 和 that",
                "把句中的 It is/was 和 that 删去，若剩余词序仍构成语法完整、意思通顺的句子，即为强调句；否则是主语从句。",
                [
                    ("It was the shift in ocean currents that disrupted coastal fisheries.", "正是洋流的变化扰乱了沿海渔业。", "去掉 It was...that 后主谓宾完整 → 强调句"),
                    ("It is widely acknowledged that early intervention improves outcomes.", "人们普遍认为早期干预能改善结果。", "去掉后不完整 → 形式主语从句"),
                ],
                "选出正确连接词：It was not until the sensor network was upgraded ___ engineers detected the micro-leaks.",
                [("when", "when"), ("that", "that"), ("which", "which")],
                "that",
                "这是 not until 的强调句型 It was not until ... that ...，强调时间状语时仍固定用 that 而非 when。",
                formula="It is/was + 被强调部分（主/宾/状） + that / who + 句子其余部分",
                pitfall="强调时间或地点状语时，不要受中文影响误填 when 或 where，必须用 that！",
            ),
        ],
    },
    {
        "id": "cet6-grammar-12",
        "version": "1.0.0",
        "stage": "cet6",
        "module": "grammar",
        "book": "四六级 / 雅思托福语法与长难句 10 讲",
        "unit_order": 12,
        "title": "六级语法 Unit 12：复杂状语从句与平行省略结构",
        "subtitle": "while / whereas 对比 · 状语从句主语省略 · 平行结构一致性",
        "items": [
            _g_item(
                "c6g12-1",
                "识别时间、条件、让步状语从句中省略“主语 + be 动词”的紧凑写法",
                "连词（when / while / if / once / unless / though）+ 分词/形容词",
                "当状语从句主语与主句主语一致（或为 it），且从句含 be 动词时，可省略主语与 be，直接保留分词、形容词或介词短语，使学术行文更精炼。",
                [
                    ("Once exposed to ultraviolet light, the polymer loses elasticity.", "一旦暴露于紫外线下，这种聚合物就会失去弹性。", "省略了 it is"),
                    ("Though modest in scale, the pilot program yielded decisive insights.", "尽管规模不大，该试点项目却产出了决定性洞见。", "省略了 it was"),
                ],
                "选出正确省略结构：Unless ___ with fresh coolant, the turbine overheats within minutes.",
                [("supplying", "supplying"), ("supplied", "supplied"), ("to supply", "to supply")],
                "supplied",
                "从句逻辑主语 the turbine 与 supply 为被动关系（Unless it is supplied），省略 it is 后保留过去分词 supplied。",
                formula="When / Once / Unless / Though + (S + be省略) + doing / done / adj.",
                pitfall="使用该省略前必须确认主从句主语一致，否则会产生悬垂修饰语病句。",
            ),
            _g_item(
                "c6g12-2",
                "利用平行结构（not only...but also / rather than / both...and）拆解长难句",
                "并列连词前后词性与句法结构对称原则",
                "在长难句中遇到 and, or, than, rather than 时，先向后看紧跟的词性或短语类型，再向前定位对称起点，可迅速理清复杂并列成分。",
                [
                    ("The policy aims not to restrict innovation, but to clarify accountability.", "该政策旨在明确问责，而非限制创新。", "not to do ... but to do 严格平行"),
                ],
                "选出满足平行结构要求的选项：Effective mentorship involves listening attentively, offering concrete feedback, and ___.",
                [("to encourage autonomy", "to encourage autonomy"), ("encouraging autonomy", "encouraging autonomy"), ("autonomy is encouraged", "autonomy is encouraged")],
                "encouraging autonomy",
                "involves 后接三个并列动名词短语：listening..., offering..., and encouraging...，词性必须一致。",
                formula="A, B, and C 须保持同一语法层级（同为动名词/不定式/名词短语/从句）",
                pitfall="写作中常出现动名词与不定式混排，破坏平行节奏并被扣语法分。",
            ),
        ],
    },
    {
        "id": "ielts-grammar-07",
        "version": "1.0.0",
        "stage": "ielts",
        "module": "grammar",
        "book": "雅思高分语法与学术句型精讲",
        "unit_order": 7,
        "title": "雅思语法 Unit 7：学术小作文动态对比与倍数表达",
        "subtitle": "Task 1 趋势描述 · 倍数/占比句型 · 非限制性定语从句补充数据",
        "items": [
            _g_item(
                "ig7-1",
                "用倍数与占比高级句型替代单一的 more than / higher than",
                "twice as + adj./adv. + as · account for · outstrip / surpass",
                "雅思 Task 1 要拿到 7+ 语法多样性分数，需交替使用“主语变化 + 介词数据”“倍数比较”与“which 非限制性定语从句”整合相邻数据点。",
                [
                    ("Solar capacity in 2024 was nearly three times as high as that in 2015.", "2024 年光伏装机量几乎是 2015 年的三倍。", "用 that 指代不可数名词 capacity"),
                    ("Wind power accounted for 28% of electricity output, compared with 12% for hydro.", "风电占发电量的 28%，而水电为 12%。", "compared with 引出简洁对比"),
                ],
                "选出语法最精准的对比句：The average commute time in City A was almost twice as long as ___ in City B.",
                [("it", "it"), ("that", "that"), ("those", "those")],
                "that",
                "同类事物异地/异时比较中，指代前面单数或不可数名词（commute time）必须用 that，复数名词用 those。",
                formula="A is twice / three times as + adj. + as that / those of B",
                pitfall="切忌用 it 替代同类异物比较对象（it 指代同一事物本身），也不可漏掉比较对象写成 twice as long as City B！",
            ),
            _g_item(
                "ig7-2",
                "使用分词短语与 which 定语从句合并连续趋势",
                "主句描述主趋势 + , peaking at / before declining to / , which ...",
                "将两句平铺直叙的“先升后降”合并为一句复合结构，显著提升学术连贯性。",
                [
                    ("Enrollment climbed steadily from 2010, peaking at 4,200 students in 2018.", "入学人数自 2010 年稳步攀升，并于 2018 年达到 4,200 人的峰值。", "peaking at 伴随结果分词"),
                ],
                "选出最地道的趋势合并句：Paper consumption rose sharply until 2012, ___ a gradual decline over the next decade.",
                [("followed by", "followed by"), ("following by", "following by"), ("which followed", "which followed")],
                "followed by",
                "过去分词短语 followed by 表示“紧接着出现……”，是雅思小作文描述转折趋势的高频高分结构。",
                formula="主句趋势, followed by + 后续名词短语 / , peaking at + 极值",
                pitfall="followed by 前面是逗号而非完整分句，不可误写成主动形式 following by。",
            ),
        ],
    },
    {
        "id": "ielts-grammar-08",
        "version": "1.0.0",
        "stage": "ielts",
        "module": "grammar",
        "book": "雅思高分语法与学术句型精讲",
        "unit_order": 8,
        "title": "雅思语法 Unit 8：大作文让步反驳与因果长难句",
        "subtitle": "Task 2 辩证论证 · While/Albeit 让步 · 抽象名词主语",
        "items": [
            _g_item(
                "ig8-1",
                "掌握“先让步肯定对方合理性，再主句反驳立论”的辩证复合句",
                "While / Granted that + 让步分句, 主句核心反驳",
                "雅思 Task 2 论证忌绝对化，使用 While/Although 引导让步从句承认反方部分合理性，再用主句提出更深层权衡，是 7.5+ 范文标配结构。",
                [
                    ("While automation displaces routine jobs, it simultaneously creates demand for technical oversight.", "尽管自动化取代了常规岗位，它同时也创造了技术监管需求。", "While 置于句首引导让步"),
                    ("The subsidy lowered ticket prices, albeit at a considerable fiscal cost.", "补贴降低了票价，尽管付出了可观的财政代价。", "albeit + 介词/形容词短语（不接完整句子）"),
                ],
                "选出语法正确的让步表达：Remote work boosts daily flexibility, ___ with potential risks to team cohesion.",
                [("although", "although"), ("albeit", "albeit"), ("despite", "despite")],
                "albeit",
                "albeit（尽管）专门用于引出介词短语、形容词或副词短语（albeit with...），简洁优雅；despite 后不接 with。",
                formula="While [完整让步从句], [主句反驳] / 主句, albeit + 形容词或介词短语",
                pitfall="切勿在 While/Although 后再加 but！英文连词二选一。",
                chunks=[
                    {"text": "While automation displaces routine jobs,", "role": "clause", "label": "While 让步状语从句"},
                    {"text": "it", "role": "subject", "label": "主句主语"},
                    {"text": "simultaneously creates", "role": "verb", "label": "主句谓语"},
                    {"text": "demand for technical oversight.", "role": "clause", "label": "核心反驳宾语"},
                ],
            ),
            _g_item(
                "ig8-2",
                "使用无灵主语（抽象名词 + 因果动词）提升学术客观感",
                "Prolonged exposure / Chronic underfunding + triggers / undermines / fosters",
                "减少过多 We should / People think，改用抽象名词短语作主语搭配精准因果动词（trigger, exacerbate, mitigate, foster），立刻呈现学术语域。",
                [
                    ("Chronic underfunding of public transit exacerbates suburban car dependency.", "公共交通长期资金不足加剧了郊区对私家车的依赖。", "抽象名词主语 + exacerbate"),
                ],
                "选出最具学术客观感的动词搭配：Excessive screen exposure before bedtime often ___ sleep quality among adolescents.",
                [("undermines", "undermines"), ("makes bad", "makes bad"), ("breaks down to", "breaks down to")],
                "undermines",
                "undermine 表示“逐渐削弱、损害”，与 sleep quality / public trust / credibility 等抽象名词高度契合。",
                formula="抽象现象名词短语 + undermines / fosters / mitigates / exacerbates + 目标概念",
                pitfall="注意抽象不可数名词或动名词短语作主语时，谓语动词必须用第三人称单数。",
            ),
        ],
    },
    {
        "id": "toefl-grammar-07",
        "version": "1.0.0",
        "stage": "toefl",
        "module": "grammar",
        "book": "托福学术长难句与语法精解",
        "unit_order": 7,
        "title": "托福语法 Unit 7：学术阅读插入语、同位语与破折号拆解",
        "subtitle": "跨越双逗号/双破折号直击主谓 · 句子简化题核心技巧",
        "items": [
            _g_item(
                "tg7-1",
                "训练在托福阅读长句中一键屏蔽插入语与同位语，秒抓主句主谓",
                "主语 + , [同位语/插入语], + 核心谓语",
                "托福地质、生物与历史文章极爱在主语和谓语之间塞入 15~25 词的同位语或破折号解释。阅读时先括号跳过成对逗号/破折号内容，立刻锁定主干。",
                [
                    ("Basalt, a dense volcanic rock formed from rapidly cooling lava, dominates the ocean floor.", "玄武岩——一种由迅速冷却的熔岩形成的致密火山岩——构成了海底主体。", "主干：Basalt dominates the ocean floor."),
                ],
                "请提取核心主谓主干：Tidal marshes—shallow coastal wetlands flooded daily by seawater—filter excess nutrients before runoff reaches open bays.",
                [
                    ("a", "seawater floods shallow coastal wetlands"),
                    ("b", "Tidal marshes filter excess nutrients"),
                    ("c", "runoff reaches open bays"),
                ],
                "b",
                "双破折号内为同位语解释，before 引导时间状语从句；主句核心主谓宾是 Tidal marshes filter excess nutrients。",
                formula="核心主语 + (双逗号 / 双破折号插入解释) + 核心谓语 + 宾语",
                pitfall="句子简化题常把双破折号内的次要定义伪装成主干逻辑来设置干扰项。",
                chunks=[
                    {"text": "Tidal marshes", "role": "subject", "label": "主句主语"},
                    {"text": "—shallow coastal wetlands flooded daily by seawater—", "role": "modifier", "label": "破折号同位语插入"},
                    {"text": "filter", "role": "verb", "label": "主句谓语"},
                    {"text": "excess nutrients", "role": "clause", "label": "直接宾语"},
                    {"text": "before runoff reaches open bays.", "role": "clause", "label": "before 时间状语从句"},
                ],
            ),
            _g_item(
                "tg7-2",
                "区分同位语从句 that 与定语从句 that/which",
                "抽象名词（hypothesis / evidence / notion）+ that + 完整句子",
                "托福学术文常用 the hypothesis / evidence / assumption that ... 展开具体论点；that 在同位语从句中不作成分、不可省略、不可换成 which。",
                [
                    ("Ice cores provide compelling evidence that atmospheric methane spiked abruptly.", "冰芯提供了大气甲烷骤增的有力证据。", "that 后句子完整，解释 evidence 内容"),
                ],
                "选出正确连接词：Recent excavations challenge the assumption ___ early trade routes were strictly overland.",
                [("which", "which"), ("that", "that"), ("what", "what")],
                "that",
                "从句 early trade routes were strictly overland 成分完整，解释抽象名词 assumption 的具体内容，属同位语从句，只能用 that。",
                formula="evidence / hypothesis / assumption / claim + that + 完整主谓宾从句",
                pitfall="同位语从句的 that 绝不能替换为 which！判断标准是看从句内部是否缺主语或宾语。",
            ),
        ],
    },
    {
        "id": "toefl-grammar-08",
        "version": "1.0.0",
        "stage": "toefl",
        "module": "grammar",
        "book": "托福学术长难句与语法精解",
        "unit_order": 8,
        "title": "托福语法 Unit 8：综合写作客观转述与条件假设结构",
        "subtitle": "反驳转述动词矩阵 · Had/Should/Were 倒装条件句",
        "items": [
            _g_item(
                "tg8-1",
                "掌握托福综合写作中精准区分“阅读主张”与“教授反驳”的转述句式",
                "The reading posits that ..., whereas the lecturer casts doubt on this claim by noting that ...",
                "综合写作要求准确呈现听读对立关系：使用 posit / contend / attribute ... to 引出阅读，用 refute / undermine / cast doubt on 引出听力反驳。",
                [
                    ("The lecturer refutes this hypothesis by pointing out that the fossil layer predates the impact.", "教授指出该化石层早于撞击事件，从而反驳了这一假说。", "by pointing out that 衔接具体证据"),
                ],
                "选出最符合托福综合写作反驳语境的表达：The professor ___ the passage's claim by citing recent satellite measurements.",
                [("casts doubt on", "casts doubt on"), ("agrees to deny", "agrees to deny"), ("argues into", "argues into")],
                "casts doubt on",
                "cast doubt on + claim/theory 表示“对某主张提出质疑”，是托福综合写作最自然地道的学术转述短语。",
                formula="The lecturer refutes / challenges / casts doubt on X by pointing out / citing Y.",
                pitfall="avoid 重复使用 say/talk about；注意第三人称单数 casts / refutes / contends。",
            ),
            _g_item(
                "tg8-2",
                "识别托福阅读与听力中的省略 if 倒装虚拟条件句",
                "Had + 主语 + done / Were + 主语 + to do / Should + 主语 + do",
                "当虚拟条件句含 had, were, should 时，可省略 if 并将这三个词提至句首构成倒装，常出现在历史因果推理与科学假设段落中。",
                [
                    ("Had the canal not been widened, regional shipping would have stalled.", "若运河当初没有拓宽，区域航运本会停滞。", "等同于 If the canal had not been widened"),
                ],
                "选出与原句等价的倒装虚拟结构：___ warmer currents shifted earlier, the glacier would have retreated decades sooner.",
                [("Had", "Had"), ("If had", "If had"), ("Having", "Having")],
                "Had",
                "主句 would have retreated 提示与过去事实相反，从句为 If warmer currents had shifted...，省略 if 后将 Had 提至句首。",
                formula="Had + S + done, S + would have done（与过去事实相反）",
                pitfall="省略 if 倒装后绝对不能再保留 if，也不能把 not 提至主语前（应为 Had it not been...）。",
            ),
        ],
    },
    # ==================== 2. 精读扩容（4 单元：CET4 / CET6 / IELTS / TOEFL 各 1 单元） ====================
    {
        "id": "cet4-read-05",
        "version": "1.0.0",
        "stage": "cet4",
        "module": "reading",
        "book": "四六级 / 雅思托福限时阅读理解实战",
        "unit_order": 5,
        "title": "CET-4 阅读实战：Digital Detox & the Attention Economy",
        "subtitle": "四级社会心理题材 · 限时 7 分钟 · 主旨推断与细节定位",
        "items": [
            _rc_item(
                "c4r5-1",
                "限时完成四级社会热点阅读，遇到生词可直接点击查词并收藏至 FSRS：",
                420,
                [
                    ("s1", "Modern smartphones are engineered to capture human attention through unpredictable notifications and endless scrolling feeds.", "现代智能手机通过不可预测的通知和无休止的信息流精心设计以捕获人类注意力。"),
                    ("s2", "A recent university survey found that undergraduates check their screens an average of 96 times per day, fragmenting deep study sessions.", "近期一项大学调查发现，本科生平均每天查看屏幕 96 次，把深度自习切得支离破碎。"),
                    ("s3", "Surprisingly, simply placing a phone face down on the desk still drains cognitive capacity because the brain works to resist checking it.", "令人惊讶的是，仅仅把手机扣在桌上依然消耗认知资源，因为大脑需要费力克制查看冲动。"),
                    ("s4", "In response, several campuses have piloted phone-free reading lounges where students lock devices in timed lockers for ninety minutes.", "作为回应，多所高校试点无手机阅览室，学生在那里将设备锁入定时储物柜 90 分钟。"),
                    ("s5", "Participants reported not only faster reading comprehension but also noticeably lower evening anxiety after just two weeks.", "参与者反馈，仅仅两周后不仅阅读理解速度提升，晚间的焦虑感也明显下降。"),
                ],
                [
                    _q(
                        "q1",
                        "细节定位",
                        "Why does leaving a phone face down on a desk still affect concentration?",
                        [
                            ("A", "Its screen brightness distracts nearby readers."),
                            ("B", "The brain expends effort resisting the urge to check it."),
                            ("C", "Notifications sound louder on wooden tables."),
                            ("D", "Students forget to turn on airplane mode."),
                        ],
                        "B",
                        "s3",
                        "第 3 句明确指出 `because the brain works to resist checking it`，故选 B。",
                    ),
                    _q(
                        "q2",
                        "措施定位",
                        "How do the pilot reading lounges help students stay focused?",
                        [
                            ("A", "By banning all laptops on campus permanently."),
                            ("B", "By locking phones in timed lockers for 90 minutes."),
                            ("C", "By reducing daily homework assignments."),
                            ("D", "By turning off campus Wi-Fi after midnight."),
                        ],
                        "B",
                        "s4",
                        "第 4 句 `lock devices in timed lockers for ninety minutes` 对应 B。",
                    ),
                    _q(
                        "q3",
                        "结果推断",
                        "What double benefit did participants notice after two weeks?",
                        [
                            ("A", "Higher test scores and longer battery life."),
                            ("B", "Faster reading comprehension and reduced evening anxiety."),
                            ("C", "More social media followers and better sleep."),
                            ("D", "Fewer library fines and shorter commutes."),
                        ],
                        "B",
                        "s5",
                        "第 5 句 `not only faster reading comprehension but also noticeably lower evening anxiety` 对应 B。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "cet6-read-04",
        "version": "1.0.0",
        "stage": "cet6",
        "module": "reading",
        "book": "四六级 / 雅思托福限时阅读理解实战",
        "unit_order": 4,
        "title": "CET-6 深度阅读：Circular Fashion & Textile Recycling",
        "subtitle": "六级产业经济与环保题材 · 限时 8 分钟 · 因果与态度题训练",
        "items": [
            _rc_item(
                "c6r4-1",
                "限时完成六级深度精读，结合句法分析与原文证据句核对答案：",
                480,
                [
                    ("s1", "Fast fashion has doubled global garment production since 2000 while cutting the average number of times a piece is worn by more than a third.", "自 2000 年以来，快时尚使全球服装产量翻倍，却将单件衣物的平均穿着次数削减了三分之一以上。"),
                    ("s2", "Although charity donation bins appear to offer a sustainable exit, less than one percent of discarded textiles are currently recycled into new clothing.", "尽管慈善捐赠箱看似提供了可持续出路，但目前只有不到 1% 的废弃纺织品被真正回收制成新衣。"),
                    ("s3", "The primary technical hurdle is blended fabric: separating cotton fibers from polyester threads without weakening yarn strength remains costly at industrial scale.", "主要技术瓶颈在于混纺面料：在不削弱纱线强度的前提下把棉纤维与涤纶丝分离，在工业规模上仍然成本高昂。"),
                    ("s4", "Emerging enzymatic recycling plants now use tailored biological catalysts to dissolve polyester selectively while leaving intact cotton fibers ready for spinning.", "新兴酶解回收工厂如今采用定制生物催化剂，选择性溶解涤纶，同时保留完整棉纤维以便重新纺纱。"),
                    ("s5", "Industry analysts caution, however, that technological breakthroughs alone cannot curb textile waste unless brands also design garments for durability and repair.", "然而行业分析师警告称，除非品牌同时以耐用与易修补为导向设计服装，否则仅靠技术突破无法遏制纺织垃圾。"),
                ],
                [
                    _q(
                        "q1",
                        "原因分析",
                        "What is the main technical obstacle preventing large-scale clothing-to-clothing recycling?",
                        [
                            ("A", "Consumers rarely use charity donation bins."),
                            ("B", "Separating blended fibers cheaply without damaging strength is difficult."),
                            ("C", "Cotton crops cannot grow alongside polyester factories."),
                            ("D", "Governments forbid the resale of second-hand textiles."),
                        ],
                        "B",
                        "s3",
                        "第 3 句指出核心技术障碍是混纺面料分离成本高且易损纱线强度，对应 B。",
                    ),
                    _q(
                        "q2",
                        "技术机制",
                        "How does enzymatic recycling handle blended fabrics?",
                        [
                            ("A", "It burns polyester to generate factory heat."),
                            ("B", "It dissolves polyester selectively while preserving intact cotton fibers."),
                            ("C", "It dyes old garments dark colors for direct resale."),
                            ("D", "It freezes textiles to shatter synthetic threads."),
                        ],
                        "B",
                        "s4",
                        "第 4 句 `dissolve polyester selectively while leaving intact cotton fibers` 对应 B。",
                    ),
                    _q(
                        "q3",
                        "观点态度",
                        "What reservation do industry analysts express in the final sentence?",
                        [
                            ("A", "Enzymes will soon replace all natural cotton farming."),
                            ("B", "Recycling technology alone is insufficient without durable, repairable design."),
                            ("C", "Fast fashion prices will double within five years."),
                            ("D", "Consumers prefer synthetic fibers over organic fabrics."),
                        ],
                        "B",
                        "s5",
                        "第 5 句 `technological breakthroughs alone cannot curb textile waste unless brands also design garments for durability and repair` 对应 B。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "ielts-read-04",
        "version": "1.0.0",
        "stage": "ielts",
        "module": "reading",
        "book": "四六级 / 雅思托福限时阅读理解实战",
        "unit_order": 4,
        "title": "IELTS Academic Reading：Biomimicry in Sustainable Architecture",
        "subtitle": "雅思学术阅读 Passage 2 难度 · 仿生建筑机制与同义替换核对",
        "items": [
            _rc_item(
                "ir4-1",
                "雅思学术阅读同义替换精训（限时 9 分钟），作答后可查看每题原文证据句：",
                540,
                [
                    ("s1", "Rather than overpowering local climates with energy-intensive air conditioning, biomimetic architects study how organisms regulate heat passively.", "仿生建筑师不再用高耗能空调硬抗当地气候，而是研究生物体如何被动调节热量。"),
                    ("s2", "A celebrated landmark in Harare, Zimbabwe, modeled its ventilation shaft network on African termite mounds that maintain a steady internal temperature despite scorching days and chilly nights.", "津巴布韦哈拉雷一座著名地标仿照非洲白蚁丘设计了通风井网络——白蚁丘在酷热白昼与寒冷夜晚之间仍能维持恒定内部温度。"),
                    ("s3", "Concrete slabs inside the building absorb excess daytime warmth, and cool night air drawn through base vents flushes that stored heat upward out of rooftop chimneys.", "建筑内部的混凝土楼板在白天吸收多余热量，夜间经底部通风口引入的凉空气再将蓄热向上排出屋顶烟囱。"),
                    ("s4", "As a result, the complex consumes roughly ten percent of the energy required by a conventional office block of comparable floor area.", "因此，该综合体仅消耗同等面积传统写字楼约 10% 的能源。"),
                    ("s5", "Critics note that passive cooling performs best in climates with wide day-night temperature swings, meaning humid equatorial cities still require hybrid dehumidification systems.", "评论者指出，被动降温在昼夜温差大的气候中表现最佳，这意味着潮湿的赤道城市仍需混合除湿系统。"),
                ],
                [
                    _q(
                        "q1",
                        "同义替换",
                        "What natural model inspired the ventilation layout of the Harare landmark?",
                        [
                            ("A", "Underground river channels in southern Africa."),
                            ("B", "African termite mounds that stabilize interior temperatures."),
                            ("C", "Desert cacti that store rainwater overnight."),
                            ("D", "Migratory bird formations that reduce wind drag."),
                        ],
                        "B",
                        "s2",
                        "第 2 句 `modeled its ventilation shaft network on African termite mounds` 与 B 构成同义替换。",
                    ),
                    _q(
                        "q2",
                        "过程原理",
                        "What happens to the heat stored in the concrete slabs overnight?",
                        [
                            ("A", "It is converted into solar electricity for lighting."),
                            ("B", "Cool night air enters from below and pushes it out through rooftop chimneys."),
                            ("C", "Mechanical compressors pump it into underground tanks."),
                            ("D", "It remains trapped inside the slabs to warm the next afternoon."),
                        ],
                        "B",
                        "s3",
                        "第 3 句 `cool night air drawn through base vents flushes that stored heat upward out of rooftop chimneys` 对应 B。",
                    ),
                    _q(
                        "q3",
                        "局限条件",
                        "Why do humid equatorial cities struggle to rely solely on this passive design?",
                        [
                            ("A", "Concrete is unavailable in tropical regions."),
                            ("B", "Passive cooling depends on wide diurnal temperature differences and cannot handle high humidity alone."),
                            ("C", "Rooftop chimneys are prohibited by urban zoning laws."),
                            ("D", "Office buildings there have smaller floor areas."),
                        ],
                        "B",
                        "s5",
                        "第 5 句指出被动降温依赖大昼夜温差，潮湿赤道城市仍需混合除湿系统，对应 B。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "toefl-read-04",
        "version": "1.0.0",
        "stage": "toefl",
        "module": "reading",
        "book": "四六级 / 雅思托福限时阅读理解实战",
        "unit_order": 4,
        "title": "TOEFL Academic Reading：Polynesian Wayfinding & Ocean Navigation",
        "subtitle": "托福人类学与海洋史题材 · 限时 9 分钟 · 细节与修辞目的题",
        "items": [
            _rc_item(
                "tr4-1",
                "托福学术阅读精训（限时 9 分钟），作答后可一键进入长难句精析：",
                540,
                [
                    ("s1", "Centuries before European mariners adopted magnetic compasses, Polynesian wayfinders routinely crossed thousands of kilometers of open Pacific Ocean in double-hulled canoes.", "早在欧洲航海家采用磁罗盘几个世纪之前，波利尼西亚领航员便已驾驶双体独木舟常态化横渡数千公里辽阔太平洋。"),
                    ("s2", "Rather than consulting paper charts, navigators memorized a dynamic star compass that tracked where key constellations rose and set along the horizon.", "领航员不依赖纸质海图，而是熟记一套动态星罗盘，追踪关键星座沿地平线升落的位置。"),
                    ("s3", "When overcast skies concealed celestial cues, seasoned masters lay flat inside the hull to feel subtle interference patterns created when ocean swells refracted around distant islands.", "当阴云遮蔽天体线索时，经验丰富的领航大师会平躺在船舱内，感受远方岛屿折射海浪涌动所形成的细微干涉波纹。"),
                    ("s4", "Additional land-finding indicators included the flight paths of seabirds returning to roost at dusk and faint greenish reflections cast onto cloud undersides by shallow coral lagoons.", "其他寻陆信号还包括黄昏归巢海鸟的飞行轨迹，以及浅水珊瑚潟湖投射在云底的淡绿色反光。"),
                    ("s5", "In 1976, the replica canoe Hokulea sailed from Hawaii to Tahiti using zero modern instruments, decisively refuting earlier theories that Pacific settlement resulted from accidental drift.", "1976 年，复刻独木舟“霍库莱阿号”在零现代仪器条件下从夏威夷航行至塔希提，彻底驳斥了早期认为太平洋定居源于偶然漂流的假说。"),
                ],
                [
                    _q(
                        "q1",
                        "细节理解",
                        "How did Polynesian navigators determine direction when clouds blocked the stars?",
                        [
                            ("A", "By dropping weighted ropes to measure sea depth."),
                            ("B", "By sensing swell refraction patterns through the canoe hull."),
                            ("C", "By releasing homing pigeons from the deck."),
                            ("D", "By anchoring until the sky cleared."),
                        ],
                        "B",
                        "s3",
                        "第 3 句 `lay flat inside the hull to feel subtle interference patterns created when ocean swells refracted around distant islands` 对应 B。",
                    ),
                    _q(
                        "q2",
                        "事实列举",
                        "Which of the following is mentioned as a visual sign of nearby land?",
                        [
                            ("A", "Greenish light reflected onto clouds from shallow coral lagoons."),
                            ("B", "Bright red algae blooming along deep ocean trenches."),
                            ("C", "Smoke columns rising from volcanic peaks."),
                            ("D", "Schools of whales swimming directly eastward."),
                        ],
                        "A",
                        "s4",
                        "第 4 句 `faint greenish reflections cast onto cloud undersides by shallow coral lagoons` 对应 A。",
                    ),
                    _q(
                        "q3",
                        "修辞目的",
                        "Why does the author mention the 1976 voyage of the Hokulea?",
                        [
                            ("A", "To show that modern GPS is unreliable in the South Pacific."),
                            ("B", "To provide concrete proof that ancient Pacific voyages were intentional rather than accidental drift."),
                            ("C", "To explain why double-hulled canoes were replaced by steamships."),
                            ("D", "To compare Hawaiian and European shipbuilding costs."),
                        ],
                        "B",
                        "s5",
                        "第 5 句 `decisively refuting earlier theories that Pacific settlement resulted from accidental drift` 对应 B。",
                    ),
                ],
            )
        ],
    },
    # ==================== 3. 精听与逐词听写扩容（4 单元：CET4 / CET6 / IELTS / TOEFL 各 1 单元） ====================
    {
        "id": "cet4-listen-06",
        "version": "1.0.0",
        "stage": "cet4",
        "module": "listening",
        "book": "四六级 / 雅思托福学术精听与听写",
        "unit_order": 6,
        "title": "CET-4 精听 Unit 6：Campus Micro-Credentials & Career Readiness",
        "subtitle": "四级校园职场新闻 · 三阶精听 + 高频词听写",
        "items": [
            _passage_item(
                "c4l6-p1",
                "第一遍盲听抓主旨，第二遍开英文点词查词，第三遍中英核对细节：",
                [
                    ("Many universities are introducing short micro-credential courses alongside traditional degree programs.", "许多大学正在传统学位课程之外引入短期微证书课程。"),
                    ("These focused modules allow undergraduates to verify practical skills such as data visualization and project budgeting.", "这些聚焦模块让本科生能够认证数据可视化、项目预算等实用技能。"),
                    ("Hiring managers report that candidates with verified portfolios adapt more quickly during their first quarter on the job.", "招聘经理反馈，拥有认证作品集的候选人在入职首季度适应得更快。"),
                    ("Career centers still advise students to pair technical certificates with strong communication and teamwork habits.", "就业指导中心仍建议学生将技术证书与良好的沟通及团队协作习惯相结合。"),
                ],
                [
                    ("credential", "/krəˈdenʃl/", "n. 资格证书；资质证明", "Many universities are introducing short micro-credential courses."),
                    ("verify", "/ˈverɪfaɪ/", "v. 核实；认证", "These focused modules allow undergraduates to verify practical skills."),
                    ("portfolio", "/pɔːtˈfəʊliəʊ/", "n. 作品集；项目档案", "Candidates with verified portfolios adapt more quickly."),
                ],
            ),
            _dictation_item(
                "c4l6-d1",
                "四级核心句逐词听写（Alt+R 重播，Alt+H 提示）：",
                "Candidates with verified portfolios adapt more quickly during their first quarter.",
                "拥有认证作品集的候选人在入职首季度适应得更快。",
                [("verified", "/ˈverɪfaɪd/", "adj. 经认证的"), ("adapt", "/əˈdæpt/", "v. 适应")],
            ),
        ],
    },
    {
        "id": "cet6-listen-03",
        "version": "1.0.0",
        "stage": "cet6",
        "module": "listening",
        "book": "四六级 / 雅思托福学术精听与听写",
        "unit_order": 3,
        "title": "CET-6 深度精听 Unit 3：Microgrid Resilience & Renewable Storage",
        "subtitle": "六级能源科技讲座 · 专业术语连读与长句听写",
        "items": [
            _passage_item(
                "c6l3-p1",
                "盲听捕捉微电网防灾逻辑，遇到陌生产业术语点击即查即收：",
                [
                    ("Extreme weather events have exposed the fragility of centralized power grids that rely on long-distance transmission lines.", "极端天气事件暴露了依赖长距离输电线的集中式电网的脆弱性。"),
                    ("Community microgrids address this vulnerability by combining rooftop solar panels with local battery storage.", "社区微电网通过将屋顶光伏板与本地电池储能相结合来应对这一脆弱性。"),
                    ("When a storm interrupts the main utility network, a microgrid automatically disconnects and keeps hospitals and shelters running.", "当风暴中断主公共电网时，微电网会自动解列运行，维持医院和避难所供电。"),
                    ("Although upfront installation costs remain substantial, declining battery prices are steadily shortening the payback period.", "尽管前期安装成本依然可观，但持续走低的电池价格正稳步缩短投资回收期。"),
                ],
                [
                    ("fragility", "/frəˈdʒɪləti/", "n. 脆弱性", "Extreme weather events have exposed the fragility of centralized power grids."),
                    ("vulnerability", "/ˌvʌlnərəˈbɪləti/", "n. 易受攻击性；弱点", "Community microgrids address this vulnerability."),
                    ("substantial", "/səbˈstænʃl/", "adj. 可观的；大量的", "Although upfront installation costs remain substantial."),
                ],
            ),
            _dictation_item(
                "c6l3-d1",
                "六级复合句逐词听写：",
                "Declining battery prices are steadily shortening the payback period.",
                "持续走低的电池价格正稳步缩短投资回收期。",
                [("steadily", "/ˈstedɪli/", "adv. 稳步地"), ("payback", "/ˈpeɪbæk/", "n. 投资回收")],
            ),
        ],
    },
    {
        "id": "ielts-listen-04",
        "version": "1.0.0",
        "stage": "ielts",
        "module": "listening",
        "book": "四六级 / 雅思托福学术精听与听写",
        "unit_order": 4,
        "title": "IELTS 学术精听 Unit 4：Museum Conservation & Multispectral Imaging",
        "subtitle": "雅思 Section 4 学术独白 · 无损文物检测与信号词捕捉",
        "items": [
            _passage_item(
                "il4-p1",
                "按雅思 Section 4 节奏盲听学术独白，重点捕捉转折与因果信号词：",
                [
                    ("Art conservators face a delicate dilemma whenever they examine centuries-old manuscripts.", "每当文物修复师检验数百年历史的古籍手稿时，都会面临棘手的两难困境。"),
                    ("Traditional chemical testing can identify historic pigments accurately, yet it requires scraping tiny paint samples off the surface.", "传统化学检测虽能准确识别历史颜料，却需要从表面刮取微小的颜料样本。"),
                    ("Multispectral imaging overcomes this drawback by illuminating artworks under narrow bands of ultraviolet and infrared light.", "多光谱成像通过在窄波段紫外光与红外光下照射艺术品克服了这一缺点。"),
                    ("Because each mineral reflects light at a distinct wavelength, researchers can reveal faded underdrawings without touching the canvas.", "由于每种矿物都以独特波长反射光线，研究人员无需触碰画布即可显现褪色的底稿草图。"),
                ],
                [
                    ("dilemma", "/dɪˈlemə/", "n. 进退两难的困境", "Art conservators face a delicate dilemma."),
                    ("pigment", "/ˈpɪɡmənt/", "n. 颜料；色素", "Traditional chemical testing can identify historic pigments."),
                    ("illuminate", "/ɪˈluːmɪneɪt/", "v. 照明；照射", "Multispectral imaging illuminates artworks under narrow bands of light."),
                ],
            ),
            _dictation_item(
                "il4-d1",
                "雅思 Section 4 核心句听写：",
                "Researchers can reveal faded underdrawings without touching the canvas.",
                "研究人员无需触碰画布即可显现褪色的底稿草图。",
                [("reveal", "/rɪˈviːl/", "v. 揭示；显现"), ("canvas", "/ˈkænvəs/", "n. 画布")],
            ),
        ],
    },
    {
        "id": "toefl-listen-04",
        "version": "1.0.0",
        "stage": "toefl",
        "module": "listening",
        "book": "四六级 / 雅思托福学术精听与听写",
        "unit_order": 4,
        "title": "TOEFL 讲座精听 Unit 4：Mycorrhizal Networks in Forest Ecology",
        "subtitle": "托福生态学课堂讲座 · 共生机制与学术转折捕捉",
        "items": [
            _passage_item(
                "tl4-p1",
                "模拟托福课堂讲座精听，抓取教授解释共生关系的例证与限定条件：",
                [
                    ("Beneath the forest floor, tree roots rarely operate in isolation; instead, they link with microscopic fungal threads called mycorrhizae.", "在森林地表之下，树根很少孤立运作；相反，它们与称为菌根的微观真菌菌丝相连。"),
                    ("In this symbiotic exchange, trees supply fungi with carbon sugars produced through photosynthesis.", "在这种共生交换中，树木向真菌提供通过光合作用产生的碳糖。"),
                    ("In return, the vast fungal web absorbs phosphorus and nitrogen from soil pores far too narrow for tree roots to enter.", "作为回报，庞大的真菌网络从树根无法进入的极细土壤孔隙中吸收磷和氮。"),
                    ("Recent isotope tracing even indicates that shaded saplings can receive modest carbon pulses from mature neighboring trees.", "近期的同位素追踪甚至表明，处于树荫下的幼苗可以从邻近成年大树获得适量的碳补给。"),
                ],
                [
                    ("symbiotic", "/ˌsɪmbaɪˈɒtɪk/", "adj. 共生的", "In this symbiotic exchange, trees supply fungi with carbon sugars."),
                    ("photosynthesis", "/ˌfəʊtəʊˈsɪnθəsɪs/", "n. 光合作用", "Carbon sugars produced through photosynthesis."),
                    ("sapling", "/ˈsæplɪŋ/", "n. 幼树；树苗", "Shaded saplings can receive modest carbon pulses."),
                ],
            ),
            _dictation_item(
                "tl4-d1",
                "托福生态学讲座核心句听写：",
                "The vast fungal web absorbs phosphorus and nitrogen from narrow soil pores.",
                "庞大的真菌网络从细小的土壤孔隙中吸收磷和氮。",
                [("absorb", "/əbˈzɔːb/", "v. 吸收"), ("pore", "/pɔː/", "n. 孔隙")],
            ),
        ],
    },
]


def write_exam_expansion_packs(
    packs_dir: Path,
    *,
    stage: str = "all",
    module: str = "all",
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, int]:
    """按筛选条件写出四六级/雅思/托福扩容课包，返回 written / skipped 统计。"""
    written = 0
    skipped = 0
    for pack in EXAM_EXPANSION_PACKS:
        if stage != "all" and pack["stage"] != stage:
            continue
        if module != "all" and pack["module"] != module:
            continue
        pack_dir = packs_dir / pack["id"]
        target = pack_dir / "lesson.json"
        if target.exists() and not force:
            skipped += 1
            continue
        if not dry_run:
            pack_dir.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written += 1
    return {"written": written, "skipped": skipped}


def main() -> None:
    """命令行入口：支持按学段与模块筛选扩容，默认保护已有课包不被覆盖。"""
    parser = argparse.ArgumentParser(description="生成四六级/雅思/托福体系化语法与精读精听扩容课包。")
    parser.add_argument(
        "--packs-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "content" / "packs",
        help="课包输出根目录（默认 content/packs）",
    )
    parser.add_argument("--stage", choices=["all", "cet4", "cet6", "ielts", "toefl"], default="all")
    parser.add_argument("--module", choices=["all", "grammar", "reading", "listening"], default="all")
    parser.add_argument("--force", action="store_true", help="强制覆盖已存在的同名课包")
    parser.add_argument("--dry-run", action="store_true", help="仅预览将生成的课包数量，不写入磁盘")
    args = parser.parse_args()

    result = write_exam_expansion_packs(
        args.packs_dir,
        stage=args.stage,
        module=args.module,
        force=args.force,
        dry_run=args.dry_run,
    )
    mode_tag = "[DRY-RUN] " if args.dry_run else ""
    print(f"{mode_tag}Exam expansion complete: written={result['written']}, skipped={result['skipped']}.")


if __name__ == "__main__":
    main()
