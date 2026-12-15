"""扩充四级(CET-4)、六级(CET-6)、雅思(IELTS)、托福(TOEFL)与小学(PRIMARY)系统语法、阅读理解、精听与口语课包。

解决原先非单词模块课包偏少及 DailyPlan 切换四级/雅思/托福时语法与阅读单元不足的问题。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from build_grammar_curriculum import _g_item
from build_listening_speaking_curriculum import _dictation_item, _passage_item, _shadow_item
from build_reading_curriculum import _q, _rc_item


def _write_pack(packs_dir: Path, payload: dict[str, Any]) -> None:
    pack_dir = packs_dir / payload["id"]
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / "lesson.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


GRAMMAR_EXPANSION: list[dict[str, Any]] = [
    # ── CET-4 系统语法 5 讲 ──
    {
        "id": "cet4-grammar-02", "stage": "cet4", "order": 2, "book": "四级核心语法与翻译句型",
        "title": "四级语法 Unit 2：五大基本句型与主谓一致核心陷阱",
        "subtitle": "SV / SVP / SVO / SVOO / SVOC · 就远原则与集合名词主谓一致",
        "items": [
            _g_item(
                "c4g2-1", "识别带有插入修饰语的主谓一致", "就远原则（as well as / together with / rather than）",
                "当主语后接 with, along with, as well as, rather than 等结构时，谓语动词单复数严格与最前面的核心主语保持一致。",
                [("The professor, together with three assistants, is conducting the experiment.", "教授和三名助手正在做实验。", "核心主语是单数 professor → is")],
                "选出正确谓语：The manager, as well as the team members, ___ invited to the forum yesterday.",
                [("were", "were"), ("was", "was"), ("are", "are")], "was",
                "as well as 遵循就远原则，核心主语 The manager 为单数且时间状语为 yesterday，故选 was。",
                formula="主语 A + (as well as / with / rather than + B) + 谓语（与 A 一致）",
                pitfall="切勿被紧挨谓语的复数名词 members 误导选成 were！",
            ),
            _g_item(
                "c4g2-2", "掌握宾语补足语（SVOC）在四级写作中的高分表达", "主谓宾宾补（make / find / keep + O + C）",
                "四级写作常用 make/find/keep + 宾语 + 形容词/分词作宾补，使句式紧凑地道。",
                [("Regular reading makes our writing more coherent.", "坚持阅读使我们的写作更加连贯。", "coherent 作形容词宾补")],
                "选出语法正确的句子补全：Cloud tools keep remote teams ___ across time zones.",
                [("connect", "connect"), ("connected", "connected"), ("connecting to", "connecting to")], "connected",
                "remote teams 与 connect 为被动状态关系（被保持连接），用过去分词 connected 作宾语补足语。",
            ),
        ],
    },
    {
        "id": "cet4-grammar-03", "stage": "cet4", "order": 3, "book": "四级核心语法与翻译句型",
        "title": "四级语法 Unit 3：高频时态辨析与客观被动语态",
        "subtitle": "现在完成时 vs 一般过去时 · 过去完成时 · 被动进行时",
        "items": [
            _g_item(
                "c4g3-1", "区分 since / over the past decade 与具体过去时间", "现在完成时（have/has done）标志词",
                "见到 over the past decade / in recent years / since + 过去时间点，主句一律用现在完成时。",
                [("Renewable energy capacity has doubled over the past five years.", "在过去五年里可再生能源装机容量翻了一番。", "over the past five years → has doubled")],
                "选出正确时态：Great changes ___ place in campus libraries since 2020.",
                [("took", "took"), ("have taken", "have taken"), ("had taken", "had taken")], "have taken",
                "since 2020 表示从过去持续到现在，且 take place 无被动语态，用 have taken。",
                formula="over the past / in recent + 时间段 → have / has + 过去分词",
                pitfall="take place / happen / occur / belong to 均为不及物动词，绝不能用被动语态！",
            ),
            _g_item(
                "c4g3-2", "掌握四级阅读高频的现在进行被动语态", "正在被……（am/is/are + being + done）",
                "当强调某项措施或工程目前正在被推进时，用 is/are being done。",
                [("New charging stations are being installed across the city.", "全市正在安装新的充电桩。", "are being installed 正在被安装")],
                "选出正确填空：The ancient manuscript ___ digitized by specialists right now.",
                [("is", "is"), ("is being", "is being"), ("has", "has")], "is being",
                "right now 提示正在进行，manuscript 与 digitize 为被动关系，用 is being digitized。",
            ),
        ],
    },
    {
        "id": "cet4-grammar-04", "stage": "cet4", "order": 4, "book": "四级核心语法与翻译句型",
        "title": "四级语法 Unit 4：非谓语动词三剑客（doing / done / to do）",
        "subtitle": "主动用 V-ing · 被动完成用 V-ed · 目的将来用 to V",
        "items": [
            _g_item(
                "c4g4-1", "通过逻辑主语秒判分词作状语的主被动", "分词作状语黄金法则",
                "看逗号后面的主句主语：主句主语是动作发出者用 V-ing；是动作承受者用过去分词 V-ed。",
                [("Seen from the hilltop, the lake looks like a mirror.", "从山顶看，湖面宛如明镜。", "the lake 是被看 → Seen")],
                "选出正确形式：___ with traditional textbooks, interactive platforms offer instant audio feedback.",
                [("Comparing", "Comparing"), ("Compared", "Compared"), ("To compare", "To compare")], "Compared",
                "主句主语 interactive platforms 是『被拿来与传统教材比较』，固定用 Compared with。",
                formula="Compared with A, B + 谓语...（与 A 相比，B……）",
            ),
            _g_item(
                "c4g4-2", "区分不定式作目的状语与出乎意料的结果", "to do / in order to do 与 only to do",
                "句首 To do... 表目的（为了……）；句尾 only to do... 表出乎意料的结果（结果却……）。",
                [("To reduce plastic waste, the cafeteria introduced reusable cups.", "为了减少塑料垃圾，食堂引入了可重复使用水杯。", "句首 To reduce 表目的")],
                "选出正确填空：___ accuracy in listening, learners should shadow native audio daily.",
                [("Improve", "Improve"), ("To improve", "To improve"), ("Improved", "Improved")], "To improve",
                "逗号后已有完整主谓句 learners should shadow...，句首用不定式 To improve 作目的状语。",
            ),
        ],
    },
    {
        "id": "cet4-grammar-05", "stage": "cet4", "order": 5, "book": "四级核心语法与翻译句型",
        "title": "四级语法 Unit 5：定语从句与『介词 + which/whom』精讲",
        "subtitle": "关系代词 vs 关系副词 · 非限制性定语从句指代整句",
        "items": [
            _g_item(
                "c4g5-1", "判断定语从句选 which 还是 where", "看从句内部是否缺主语或宾语",
                "先行词是地点名词时，若从句缺主语或宾语仍用 which/that；若从句主谓宾完整、只缺地点状语才用 where（= in/at which）。",
                [("This is the museum which we visited last month.", "这就是我们上个月参观的博物馆。", "visited 缺宾语 → which")],
                "选出正确关系词：Students prefer study spaces ___ they can discuss projects quietly.",
                [("which", "which"), ("where", "where"), ("what", "what")], "where",
                "从句 they can discuss projects 主谓宾完整，缺地点状语『在那些空间里』，故用 where。",
            ),
            _g_item(
                "c4g5-2", "用『, which...』替代碎句提升四级作文档次", "which 引导非限制性定语从句指代前面整件事",
                "逗号后用 which（绝不能用 that）指代前面整个主句所述事实，常译为『这一点……』。",
                [("More commuters choose subways, which eases rush-hour traffic.", "更多通勤者选择地铁，这缓解了高峰交通。", ", which 指代前面整句")],
                "选出正确连接词：Daily review strengthens long-term memory, ___ has been confirmed by cognitive tests.",
                [("that", "that"), ("which", "which"), ("what", "what")], "which",
                "逗号后非限制性定语从句指代前文整句内容，只能用 which（或 as），不能用 that 或 what。",
            ),
        ],
    },
    {
        "id": "cet4-grammar-06", "stage": "cet4", "order": 6, "book": "四级核心语法与翻译句型",
        "title": "四级语法 Unit 6：名词性从句与翻译高频倒装/虚拟句型",
        "subtitle": "what 主语/表语从句 ·同位语从句 · Not only 部分倒装",
        "items": [
            _g_item(
                "c4g6-1", "精准区分 that 与 what 引导的名词性从句", "what = the thing(s) that（既引导从句又充当成分）",
                "在主语/宾语/表语从句中：从句不缺成分且句意确定用 that；从句缺主/宾/表语指『所……的事物』用 what。",
                [("What matters most in language learning is consistent daily input.", "语言学习中最重要的是持续的每日输入。", "What 作主语从句的主语")],
                "选出正确引导词：___ impressed the examiners was her clear pronunciation.",
                [("That", "That"), ("What", "What"), ("Which", "Which")], "What",
                "主语从句缺少主语（什么打动了考官），用 What 引导并充当从句主语。",
            ),
            _g_item(
                "c4g6-2", "掌握四级翻译满分句型 Not only... but also 部分倒装", "否定词置于句首引起主句/前一分句部分倒装",
                "Not only 放句首时，紧跟它的第一分句必须写成一般疑问句语序（助动词/情态动词/be 提前），but also 后面的第二分句不倒装！",
                [("Not only does exercise build stamina, but it also relieves anxiety.", "运动不仅增强耐力，还能缓解焦虑。", "前倒 does exercise build，后不倒")],
                "选出正确语序：Not only ___ energy, but urban trees also filter airborne dust.",
                [("they save", "they save"), ("do they save", "do they save"), ("saved they", "saved they")], "do they save",
                "Not only 位于句首触发第一分句部分倒装，一般现在时复数主语借助动词 do → do they save。",
            ),
        ],
    },

    # ── IELTS 学术语法与长难句 5 讲 ──
    {
        "id": "ielts-grammar-02", "stage": "ielts", "order": 2, "book": "雅思学术语法与高分句式",
        "title": "雅思语法 Unit 2：Task 2 议论文让步转折与因果链构建",
        "subtitle": "While / Whereas / Granted that · 避免中式 Although... but...",
        "items": [
            _g_item(
                "ig2-1", "用 While 句首让步构建剑桥考官范文段落首句", "While [让步承认对立观点], [主句亮出核心立场]",
                "雅思写作 GRA 7+ 核心技巧：一句之内先用 While/Although 让步承认合理面，主句直接推进作者主张，严禁再加 but！",
                [("While online courses widen access to lectures, face-to-face seminars remain indispensable for critical debate.", "尽管网课拓宽了听课渠道，但面对面研讨课对思辨讨论仍不可或缺。", "While 让步 + 主句核心论点")],
                "选出符合英语语法规范的衔接：Although automation replaces repetitive labor, ___ new roles in system maintenance.",
                [("but it creates", "but it creates"), ("it simultaneously creates", "it simultaneously creates"), ("however creates", "however creates")],
                "it simultaneously creates",
                "Although 与 but 绝不能共现于同一主从复合句中，主句直接写主谓结构即可。",
                pitfall="Although/Though/While 引导从句时，主句千万不要顺手写 but！",
            ),
            _g_item(
                "ig2-2", "用 thereby + V-ing 写出高分因果结果链", "主谓宾 + , thereby + 现在分词（从而导致……）",
                "替代生硬的 so it can...，用 `, thereby reducing / fostering...` 自然衔接动作带来的连锁结果。",
                [("Congestion charges discourage solo driving, thereby curbing urban carbon emissions.", "拥堵费抑制了单人驾车，从而控制了城市碳排放。", ", thereby curbing 结果状语")],
                "选出正确形式：Public libraries provide free digital archives, thereby ___ the educational gap.",
                [("narrow", "narrow"), ("narrowing", "narrowing"), ("narrowed", "narrowed")], "narrowing",
                "thereby 为副词（非连词），不能直接连接两个谓语动词，需搭配现在分词 narrowing 作结果状语。",
            ),
        ],
    },
    {
        "id": "ielts-grammar-03", "stage": "ielts", "order": 3, "book": "雅思学术语法与高分句式",
        "title": "雅思语法 Unit 3：Task 1 图表比较、倍数与伴随分词结构",
        "subtitle": "accounted for · with + 名词 + V-ing/V-ed 数据支撑结构",
        "items": [
            _g_item(
                "ig3-1", "用 with 复合结构在趋势句后精准附带具体数据", "主句趋势描述 + , with + 对象 + reaching / standing at + 数值",
                "雅思小作文 7.5 分标配句式：主句写总体升降，逗号后用 with + 名词 + 现在分词补足起止数值。",
                [("Solar output rose sharply, with generation reaching 420 terawatt-hours in 2025.", "太阳能产量大幅上升，2025 年发电量达到 420 太瓦时。", "with generation reaching...")],
                "选出正确非谓语形式：Rail freight expanded steadily, with total volume ___ 85 million tons by 2024.",
                [("hit", "hit"), ("hitting", "hitting"), ("was hitting", "was hitting")], "hitting",
                "with 介词复合结构中不能出现完整谓语动词 was hitting，total volume 与 hit 为主动关系，用 hitting。",
            ),
            _g_item(
                "ig3-2", "掌握 compared with / twice as high as that of 比较对象一致", "比较结构中的指代代词 that / those",
                "比较不同地区的某项指标时，单数/不可数指标用 that of，复数名词用 those of，避免拿『指标』误与『国家』直接比较。",
                [("The recycling rate of Germany was twice as high as that of the UK.", "德国的回收率是英国回收率的两倍。", "that 指代 the recycling rate")],
                "选出正确代词：Housing costs in coastal metropolises far exceed ___ in inland towns.",
                [("that", "that"), ("those", "those"), ("it", "it")], "those",
                "先行替代复数名词 Housing costs，必须使用复数指示代词 those。",
            ),
        ],
    },
    {
        "id": "ielts-grammar-04", "stage": "ielts", "order": 4, "book": "雅思学术语法与高分句式",
        "title": "雅思语法 Unit 4：学术阅读多层后置定语与同位语从句拆解",
        "subtitle": "抽象名词 + that 同位语从句 · 分词短语层层修饰",
        "items": [
            _g_item(
                "ig4-1", "一眼区分同位语从句与定语从句中的 that", "evidence / assumption / claim / consensus + that + 完整陈述句",
                "当 that 前面是 assumption, notion, evidence 等抽象名词，且 that 后是成分完整的陈述句（解释该名词的具体内容）时，为同位语从句，that 不作成分但不可省。",
                [("The assumption that bilingualism delays speech in children has been refuted.", "认为双语会推迟儿童语言发育的假设已被推翻。", "核心主干：The assumption has been refuted.")],
                "找出本句的主句谓语：The widespread belief that longer school hours automatically boost grades ignores student fatigue.",
                [("automatically boost", "automatically boost"), ("ignores", "ignores"), ("boost grades", "boost grades")], "ignores",
                "that longer school hours... grades 是解释 belief 的同位语从句；整句真正的主干是 The belief ignores student fatigue。",
            ),
            _g_item(
                "ig4-2", "快速定位介词 + which 引导的学术定语从句", "by which / through which / on which",
                "雅思阅读常出现 the mechanism by which...（借由该机制……）或 the extent to which...（在……程度上）。",
                [("Researchers identified the pathway through which tree canopies cool urban streets.", "研究人员查明了树冠给城市街道降温的途径。", "cool urban streets through the pathway")],
                "选出正确介词搭配：The degree ___ early nutrition shapes adult health surprised the panel.",
                [("in which", "in which"), ("to which", "to which"), ("at which", "at which")], "to which",
                "固定搭配 to a certain degree（在某种程度上），移至定语从句关系词前即为 the degree to which。",
            ),
        ],
    },
    {
        "id": "ielts-grammar-05", "stage": "ielts", "order": 5, "book": "雅思学术语法与高分句式",
        "title": "雅思语法 Unit 5：学术客观表达、形式主语与名词化升格",
        "subtitle": "It is widely acknowledged that... · 动词转名词化提升正式度",
        "items": [
            _g_item(
                "ig5-1", "用形式主语被动句替代口语化 I think / People say", "It is widely argued / well documented that...",
                "学术写作避免过多主观第一人称，改用形式主语 It + 被动评价结构展现客观严谨度。",
                [("It is well documented that sleep deprivation impairs working memory.", "大量文献证实睡眠不足会损害工作记忆。", "It 形式主语，that 从句为真主语")],
                "选出最符合雅思学术写作语域的表达：___ urgent investment in flood defenses is required.",
                [("Everybody knows", "Everybody knows"), ("There is a growing consensus that", "There is a growing consensus that"), ("We all feel", "We all feel")],
                "There is a growing consensus that",
                "There is a growing consensus that...（越来越多的共识认为……）属于标准学术书面语域。",
            ),
            _g_item(
                "ig5-2", "利用名词化（Nominalization）压缩松散分句", "将形容词/动词短语浓缩为名词主语",
                "把 Because cities expand rapidly, habitats shrink 浓缩为 Rapid urban expansion accelerates habitat loss，信息密度翻倍。",
                [("Prolonged exposure to traffic noise elevates stress hormones.", "长期暴露在交通噪音中会升高应激激素。", "Prolonged exposure 名词化主语")],
                "选出正确的介词补全名词化主语：The rapid adoption ___ electric buses has improved air quality.",
                [("of", "of"), ("to", "to"), ("for", "for")], "of",
                "the adoption of...（对……的采用），及物动词名词化后常用 of 引出原动作受事。",
            ),
        ],
    },
    {
        "id": "ielts-grammar-06", "stage": "ielts", "order": 6, "book": "雅思学术语法与高分句式",
        "title": "雅思语法 Unit 6：虚拟语气与情态动词过去推测",
        "subtitle": "Without / But for 含蓄虚拟 · could/might/must have done",
        "items": [
            _g_item(
                "ig6-1", "掌握 Without / Were it not for 含蓄虚拟句式", "Without A, B would have + 过去分词",
                "论证某项政策或发明的不可替代性时，用 Without / But for + 名词短语，主句用 would (not) have done（与过去相反）或 would do（与现在相反）。",
                [("Without strict wetland protection, migratory birds would have lost their winter refuge.", "若没有严格的湿地保护，候鸟早已失去越冬栖息地。", "与过去事实相反 → would have lost")],
                "选出正确形式：Without cold-chain logistics, fresh vaccines ___ remote clinics in time last winter.",
                [("cannot reach", "cannot reach"), ("could not have reached", "could not have reached"), ("will not reach", "will not reach")],
                "could not have reached",
                "last winter 表明与过去事实相反，主句用 could not have + 过去分词 reached。",
            ),
            _g_item(
                "ig6-2", "区分 must have done 与 should have done", "对过去的肯定推测 vs 本该做却未做的责备/遗憾",
                "must have done = 过去一定做过（推测）；should / ought to have done = 过去本应该做（实际没做）。",
                [(" urban planners should have preserved more green corridors decades ago.", "城市规划者几十年前本该保留更多绿色廊道。", "实际未保留的遗憾")],
                "选出符合句意的情态结构：The stone tools match coastal quarries, so ancient traders ___ them by boat.",
                [("should have carried", "should have carried"), ("must have transported", "must have transported"), ("needn't have taken", "needn't have taken")],
                "must have transported",
                "根据考古证据对过去事实作出有把握的逻辑推断，用 must have transported（当年一定是通过船运的）。",
            ),
        ],
    },

    # ── TOEFL 学术长难句语法 5 讲 ──
    {
        "id": "toefl-grammar-02", "stage": "toefl", "order": 2, "book": "托福学术阅读长难句精讲",
        "title": "托福语法 Unit 2：学术阅读四大倒装句秒解（否定/Only/So/地点）",
        "subtitle": "Seldom / Little / Only when 部分倒装 · 介词短语置于句首全部倒装",
        "items": [
            _g_item(
                "tg2-1", "还原『介词短语 + 不及物动词 + 长主语』全部倒装句", "方位/范围介词短语放句首 → 谓语直接置于主语前",
                "托福阅读极爱把长主语甩到句尾：Among the most striking adaptations of desert plants is their ability to store water.",
                [("Among the ruins stood three carved limestone columns.", "废墟之中矗立着三根雕刻精美的石灰岩柱。", "正常语序：Three columns stood among the ruins.")],
                "在句子 `At the core of the debate lies the question of how coral larvae navigate.` 中，真正的主语是？",
                [("the core of the debate", "the core of the debate"), ("the question of how coral larvae navigate", "the question of how coral larvae navigate"), ("coral larvae", "coral larvae")],
                "the question of how coral larvae navigate",
                "At the core... 为句首介词短语触发全部倒装，谓语 lies 后面才是真正的主语 the question...。",
            ),
            _g_item(
                "tg2-2", "识别 Only + 状语从句置于句首的主句倒装", "Only when [从句不倒装] + 助动词 + 主句主语 + 动词原形",
                "注意倒装位置：Only when 引导的从句本身保持正常主谓语序，真正发生部分倒装的是后面的主句！",
                [("Only when temperatures drop below zero do these alpine seeds germinate.", "只有当气温降到零度以下时，这些高山种子才会发芽。", "主句 do these alpine seeds germinate 倒装")],
                "选出正确结构：Only after radio telescopes were invented ___ faint cosmic background radiation.",
                [("astronomers detected", "astronomers detected"), ("did astronomers detect", "did astronomers detect"), ("detected astronomers", "detected astronomers")],
                "did astronomers detect",
                "Only + 时间状语从句置于句首，主句采用部分倒装（借过去时助动词 did + 主语 + 动词原形 detect）。",
            ),
        ],
    },
    {
        "id": "toefl-grammar-03", "stage": "toefl", "order": 3, "book": "托福学术阅读长难句精讲",
        "title": "托福语法 Unit 3：独立主格结构与自然科学描写长句",
        "subtitle": "逻辑主语 + 分词/形容词/介词短语（前后主语不同时的伴随结构）",
        "items": [
            _g_item(
                "tg3-1", "看懂没有连词却多出一组『名词 + 分词』的独立主格", "名词 A + V-ing/V-ed, 主句主语 B + 谓语",
                "当状语部分的逻辑主语与主句主语不同时，保留该逻辑主语并把动词变为分词，即为独立主格结构。",
                [("The glacier having retreated, pioneer mosses colonized the bare rock.", "冰川消退之后，先锋苔藓在裸岩上定居下来。", "The glacier having retreated 为独立主格表时间/原因")],
                "选出正确形式补全独立主格：All surface water ___ up, the amphibians burrowed deep into the mud.",
                [("dried", "dried"), ("having dried", "having dried"), ("was dried", "was dried")], "having dried",
                "逗号连接两套主语且无连词，不能用完整谓语 was dried；water 与 dry up 为主动先后完成关系，用 having dried。",
            ),
            _g_item(
                "tg3-2", "识别独立主格中的 being 省略现象", "名词 + 形容词短语 / 介词短语（省略了 being）",
                "托福生物/地理文章常在主句后跟 `each + 形容词/介词短语` 对前文复数事物作补充细分说明。",
                [("The reef hosts fifty fish species, many of them endemic to this lagoon.", "该礁区栖息着 50 种鱼类，其中许多是该泻湖特有的。", "many of them (being) endemic...")],
                "选出正确形式：The crater contains three mineral layers, the oldest ___ back four billion years.",
                [("dates", "dates"), ("dating", "dating"), ("dated by", "dated by")], "dating",
                "无连词连接逗号后的分句，不能用谓语动词 dates；date back（追溯到）为不及物主动用法，用现在分词 dating 构成独立主格。",
            ),
        ],
    },
    {
        "id": "toefl-grammar-04", "stage": "toefl", "order": 4, "book": "托福学术阅读长难句精讲",
        "title": "托福语法 Unit 4：强调句型（It is... that）与形式宾语结构",
        "subtitle": "剥离 It was not until... that... · make/render it + adj. + to do",
        "items": [
            _g_item(
                "tg4-1", "用『删壳法』一秒区分强调句与形式主语从句", "去掉 It is/was 与 that 后若剩余部分仍是完整句 → 强调句",
                "托福阅读句子简化题必考：It was the rise of steamships that transformed Atlantic trade — 焦点在被强调的原因 the rise of steamships。",
                [("It was not until the 1960s that plate tectonics gained wide acceptance.", "直到 20 世纪 60 年代，板块构造学说才获得广泛认可。", "强调时间状语 not until the 1960s")],
                "选出正确连接词：It was precisely because tin was scarce ___ Bronze Age kingdoms established long trade routes.",
                [("which", "which"), ("that", "that"), ("so", "so")], "that",
                "It was + 被强调原因状语从句 + that + 主句其余部分，强调句固定搭配用 that。",
            ),
            _g_item(
                "tg4-2", "掌握托福高频形式宾语 make / render it possible to do", "动词 + it（形式宾语）+ 形容词宾补 + (for sb.) + to do / that 从句",
                "当真正宾语是不定式或 that 从句且后面带有宾补时，英语必须先放形式宾语 it，再写宾补，最后放真宾语。",
                [("Satellite radar makes it possible to map subglacial lakes beneath Antarctica.", "卫星雷达使绘制南极冰下湖泊地图成为可能。", "it 指代后面的 to map...")],
                "选出语法正确的表达： lighter composite materials made ___ to fly farther on less fuel.",
                [("aircraft possible", "aircraft possible"), ("it possible for aircraft", "it possible for aircraft"), ("possible for aircraft", "possible for aircraft")],
                "it possible for aircraft",
                "make + it（形式宾语）+ possible（宾补）+ for aircraft to fly...，形式宾语 it 绝对不能省略。",
            ),
        ],
    },
    {
        "id": "toefl-grammar-05", "stage": "toefl", "order": 5, "book": "托福学术阅读长难句精讲",
        "title": "托福语法 Unit 5：多重并列对称、省略与插入语剥离",
        "subtitle": "not A but B · 双破折号插入语 · 状语从句主语+be省略",
        "items": [
            _g_item(
                "tg5-1", "在句子简化题中快速识破 not... but (rather)... 核心重心", "not A, but (rather) B（不是 A，而是 B）",
                "托福长难句常在 not 后面跟长达两行的修饰成分，阅读时重心应直接锁定在 but rather 之后的 B！",
                [("Migration is triggered not by sudden cold snaps, but rather by gradual changes in daylight length.", "迁徙并非由突如其来的寒潮触发，而是由日照时长的渐进变化触发。", "重心在 but rather by...")],
                "选出对称并列正确的一项：Ancient glassmakers valued quartz not for its rarity ___ for its purity.",
                [("and", "and"), ("but", "but"), ("or", "or")], "but",
                "not for A, but for B 构成严格对称的否定转折介词短语并列。",
            ),
            _g_item(
                "tg5-2", "还原 when / while / if / once + 分词或形容词的状语从句省略", "当从句主语与主句主语一致且含 be 动词时，可省略『主语 + be』",
                "When exposed to ultraviolet light, the mineral glows green = When (the mineral is) exposed to...",
                [("Once established in a new habitat, invasive grasses outcompete native flora.", "一旦在新栖息地扎根，入侵草类就会在竞争中压倒本土植物。", "Once (they are) established...")],
                "选出正确形式：Though ___ fragile, spider silk possesses higher tensile strength than steel of equal weight.",
                [("appears", "appears"), ("seemingly", "seemingly"), ("it seemingly", "it seemingly")], "seemingly",
                "Though (spider silk is) seemingly fragile 省略了主语与系动词 is，保留副词 seemingly 修饰形容词 fragile。",
            ),
        ],
    },
    {
        "id": "toefl-grammar-06", "stage": "toefl", "order": 6, "book": "托福学术阅读长难句精讲",
        "title": "托福语法 Unit 6：综合写作与讲座听力高频逻辑信号词体系",
        "subtitle": "Despite vs Regardless of · 归因（attribute A to B）与反驳表达",
        "items": [
            _g_item(
                "tg6-1", "严格区分介词短语 Despite / In spite of 与连词 Even though", "Despite + 名词/动名词 vs Even though + 完整主谓句",
                "若后面只有名词短语用 Despite；若后面有完整谓语动词，必须用 Even though 或 Despite the fact that...。",
                [("Despite harsh arctic winds, tundra shrubs survive by growing close to the ground.", "尽管北极寒风凛冽，苔原灌木通过贴地生长存活下来。", "Despite + 名词短语 harsh arctic winds")],
                "选出正确引导词：___ early critics doubted the feasibility of reusable rockets, launch costs have fallen dramatically.",
                [("Despite", "Despite"), ("In spite of", "In spite of"), ("Even though", "Even though")], "Even though",
                "空格后 early critics doubted... 是包含主谓宾的完整句子，必须使用从属连词 Even though。",
            ),
            _g_item(
                "tg6-2", "掌握托福综合写作反驳阅读论点的标准句型", "cast doubt on / challenge the claim that...",
                "托福综合写作核心是准确传达听力教授如何逐点反驳阅读材料（cast doubt on / contend that...）。",
                [("The lecturer challenges the reading's claim that dams alone caused the salmon decline.", "教授反驳了阅读材料关于仅水坝就导致鲑鱼减少的主张。", "claim + that 同位语从句")],
                "选出正确搭配：Historians attribute the city's prosperity ___ its strategic harbor rather than silver mines.",
                [("for", "for"), ("to", "to"), ("with", "with")], "to",
                "attribute A to B（把 A 归因于 B）是托福阅读与写作最高频的因果搭配。",
            ),
        ],
    },
]


READING_EXPANSION: list[dict[str, Any]] = [
    {
        "id": "primary-read-05", "stage": "primary", "order": 5, "book": "小学绘本分级阅读",
        "title": "小学绘本阅读 Unit 5：Barnaby the Library Dog（图书馆里的陪伴犬）",
        "subtitle": "校园温暖故事 · 克服朗读紧张与细节理解",
        "items": [
            _rc_item(
                "pr5-1", "阅读小女孩莉莉和图书馆陪伴犬的故事，完成理解题：", 180,
                [
                    ("s1", "Every Saturday morning, a gentle golden dog named Barnaby sits on a blue rug in the town library.", "每周六早晨，一只名叫巴纳比的温顺金毛犬都会坐在镇图书馆的蓝色地毯上。"),
                    ("s2", "Lily used to feel shy when reading English aloud in front of her classmates.", "莉莉以前在同学们面前大声朗读英语时总是很害羞。"),
                    ("s3", "At the library, Barnaby listened quietly and wagged his tail whenever Lily finished a page.", "在图书馆里，每当莉莉读完一页，巴纳比就安静地听着并摇摇尾巴。"),
                    ("s4", "After two months, Lily became a confident reader and won a star sticker from her teacher.", "两个月后，莉莉变成了自信的小读者，还赢得了老师的星星贴纸。"),
                ],
                [
                    _q("q1", "细节定位", "When does Barnaby visit the town library?",
                       [("A", "Every Monday night"), ("B", "Every Saturday morning"), ("C", "Every Sunday afternoon")],
                       "B", "s1", "第 1 句明确写明 `Every Saturday morning, a gentle golden dog named Barnaby sits...`。"),
                    _q("q2", "推理变化", "How did Lily change after reading to Barnaby for two months?",
                       [("A", "She became a confident reader"), ("B", "She stopped going to school"), ("C", "She bought a blue rug")],
                       "A", "s4", "第 4 句指出 `After two months, Lily became a confident reader`。"),
                ],
            )
        ],
    },
    {
        "id": "cet4-read-03", "stage": "cet4", "order": 3, "book": "四级仔细阅读真题演练",
        "title": "CET-4 仔细阅读 Unit 3：Campus 'Quiet Hours' & Deep Focus",
        "subtitle": "大学无手机自习室实验 · 因果定位与态度推断（限时 7 分钟）",
        "items": [
            _rc_item(
                "c4r3-1", "请在 7 分钟内读完短文并完成 2 道四级仔细阅读题（交卷后点击证据定位核对）：", 420,
                [
                    ("s1", "Even a silent smartphone lying face-down on a desk can drain cognitive capacity, according to a semester-long study at three universities.", "三所大学开展的一项为期一学期的研究表明，即便把静音手机扣放在桌面上，也会消耗认知注意力。"),
                    ("s2", "Students who stored their phones in hallway lockers before entering reading rooms completed problem sets 22% faster than peers who kept phones within reach.", "进入阅览室前把手机锁在走廊储物柜里的学生，完成习题集的速度比手机放在手边的同龄人快 22%。"),
                    ("s3", "Initially, nearly half of the participants reported mild restlessness during the first week without instant notifications.", "起初，近一半参与者在没有即时通知的第一周里报告了轻微的焦躁不安。"),
                    ("s4", "By the third week, however, 78% voluntarily booked the locker-equipped quiet zones for exam preparation.", "然而到了第三周，78% 的学生主动预约了配有储物柜的无手机静音区来备考。"),
                ],
                [
                    _q("q1", "实验发现", "What did the university study find about keeping a silent phone on the desk?",
                       [("A", "It helps students check dictionaries faster."), ("B", "It still consumes part of students' mental focus."), ("C", "It has no effect once notifications are muted."), ("D", "It improves group discussion efficiency.")],
                       "B", "s1", "第 1 句 `drain cognitive capacity` 对应选项 B `consumes part of students' mental focus`（同义替换）。"),
                    _q("q2", "态度转变", "How did most participants react to the phone-free zones by the third week?",
                       [("A", "They dropped out of the experiment."), ("B", "They complained to library staff."), ("C", "They actively chose those zones for studying."), ("D", "They asked for louder alarm reminders.")],
                       "C", "s4", "第 4 句 `78% voluntarily booked the locker-equipped quiet zones` 对应 `actively chose those zones`。"),
                ],
            )
        ],
    },
    {
        "id": "cet4-read-04", "stage": "cet4", "order": 4, "book": "四级仔细阅读真题演练",
        "title": "CET-4 仔细阅读 Unit 4：Reusable Packaging in Takeout Delivery",
        "subtitle": "环保商业模式阅读 · 细节障碍分析与主旨归纳",
        "items": [
            _rc_item(
                "c4r4-1", "阅读外卖循环餐盒试点报道并完成考题：", 420,
                [
                    ("s1", "Several university towns have piloted stainless-steel returnable containers for takeout meals to cut single-use plastic waste.", "几个大学城已试点使用不锈钢可回收外卖餐盒，以减少一次性塑料垃圾。"),
                    ("s2", "Life-cycle assessments show that a steel container must be reused at least fifteen times to offset the energy required to manufacture and wash it.", "生命周期评估显示，一个不锈钢餐盒至少要重复使用 15 次，才能抵消制造和清洗它所消耗的能源。"),
                    ("s3", "When return bins were placed only inside restaurants, return rates hovered below 40% because diners found extra trips inconvenient.", "当回收箱只设在餐厅内部时，归还率徘徊在 40% 以下，因为用餐者觉得专程跑一趟很麻烦。"),
                    ("s4", "Installing smart drop-off kiosks at dormitory entrances raised the return rate above 88% within a single month.", "在宿舍楼门口安装智能归还柜后，仅一个月内归还率就跃升至 88% 以上。"),
                ],
                [
                    _q("q1", "条件细节", "Under what condition do steel takeout containers achieve real environmental benefits?",
                       [("A", "When they are recycled after a single meal."), ("B", "When each container is reused fifteen times or more."), ("C", "When washed exclusively with cold water."), ("D", "When priced lower than paper boxes.")],
                       "B", "s2", "第 2 句 `must be reused at least fifteen times to offset the energy...` 直接对应选项 B。"),
                    _q("q2", "关键对策", "What measure dramatically boosted container return rates?",
                       [("A", "Charging heavy fines on students."), ("B", "Placing convenient return kiosks near dormitories."), ("C", "Closing campus cafeterias at night."), ("D", "Offering free desserts for paper bags.")],
                       "B", "s4", "第 4 句指出在宿舍入口设置智能回收点使归还率升至 88% 以上。"),
                ],
            )
        ],
    },
    {
        "id": "cet6-read-03", "stage": "cet6", "order": 3, "book": "六级深度学术阅读",
        "title": "CET-6 深度阅读 Unit 3：Algorithmic Recommendations & Reading Breadth",
        "subtitle": "算法推荐与知识视野窄化 · 对比论证与作者观点题",
        "items": [
            _rc_item(
                "c6r3-1", "限时 8 分钟完成六级深度阅读并核对证据句：", 480,
                [
                    ("s1", "Recommendation engines excel at predicting articles users will click immediately, yet optimizing solely for engagement often narrows intellectual curiosity.", "推荐引擎擅长预测用户会立即点击的文章，但单纯针对点击互动做优化往往会收窄求知视野。"),
                    ("s2", "In a controlled trial involving 4,000 readers, participants fed purely personalized feeds read 30% more headlines within familiar topics but recalled fewer cross-disciplinary concepts.", "在一项涉及 4000 名读者的对照试验中，只看个性化信息流的受试者在熟悉话题上多读了 30% 的标题，但记住的跨学科概念更少。"),
                    ("s3", "Conversely, readers whose feeds reserved one-fifth of slots for serendipitous science and history essays reported higher long-term satisfaction.", "相反，信息流中保留五分之一版面给偶遇式科学与历史文章的读者，报告了更高的长期满意度。"),
                    ("s4", "The authors conclude that healthy digital platforms should balance immediate relevance with deliberate exposure to unfamiliar ideas.", "作者总结认为，健康的数字平台应在即时相关性与刻意接触陌生思想之间取得平衡。"),
                ],
                [
                    _q("q1", "实验对比", "What happened to readers who received purely personalized feeds in the trial?",
                       [("A", "They abandoned digital reading altogether."), ("B", "They consumed more familiar content at the expense of broader knowledge."), ("C", "They scored higher on cross-disciplinary recall."), ("D", "They wrote more science and history essays.")],
                       "B", "s2", "第 2 句指出他们读了更多熟悉领域标题，但跨学科概念记忆更少，即以牺牲广度为代价。"),
                    _q("q2", "主旨结论", "What design principle do the researchers advocate for digital reading platforms?",
                       [("A", "Eliminating all recommendation algorithms."), ("B", "Blending relevant picks with purposeful novelty."), ("C", "Restricting users to five articles a day."), ("D", "Prioritizing click speed over accuracy.")],
                       "B", "s4", "第 4 句 `balance immediate relevance with deliberate exposure to unfamiliar ideas` 对应 `Blending relevant picks with purposeful novelty`。"),
                ],
            )
        ],
    },
    {
        "id": "ielts-read-03", "stage": "ielts", "order": 3, "book": "剑桥雅思学术阅读精选",
        "title": "IELTS Academic Reading Unit 3：Heat-Tolerant Coral Reef Restoration",
        "subtitle": "海洋生物学话题 · 学者观点匹配与同义替换精练",
        "items": [
            _rc_item(
                "ir3-1", "限时 8 分钟完成雅思学术阅读训练：", 480,
                [
                    ("s1", "Marine biologists once assumed that transplanting fast-growing coral fragments onto degraded reefs was sufficient to restore coastal ecosystems.", "海洋生物学家曾以为，将生长迅速的珊瑚断枝移植到退化礁盘上就足以恢复海岸生态系统。"),
                    ("s2", "Recurring marine heatwaves, however, have bleached many restored plots within three years whenever nursery stock lacked genetic diversity.", "然而，只要苗圃珊瑚株缺乏遗传多样性，反复出现的海洋热浪就会在三年内使许多修复样地再次白化。"),
                    ("s3", "Teams in northern Australia now cross-breed corals from naturally warm shallow lagoons with colonies from cooler outer reefs.", "澳大利亚北部的研究团队如今将来自天然温暖浅泻湖的珊瑚与较凉爽外礁的种群进行杂交培育。"),
                    ("s4", "While selective breeding boosts thermal resilience, ecologists caution that it cannot substitute for global reductions in greenhouse gas emissions.", "尽管选育提高了耐热韧性，但生态学家警告说，它不能替代全球温室气体减排。"),
                ],
                [
                    _q("q1", "原因分析", "Why did many early coral restoration plots fail during subsequent heatwaves?",
                       [("A", "The fragments grew too slowly in shallow water."), ("B", "The transplanted corals came from overly uniform genetic stock."), ("C", "Predatory fish destroyed the outer reefs."), ("D", "Local lagoons became too cold in winter.")],
                       "B", "s2", "第 2 句 `whenever nursery stock lacked genetic diversity` 对应 `overly uniform genetic stock`。"),
                    _q("q2", "作者/专家限定态度", "What reservation do ecologists express regarding selective coral breeding?",
                       [("A", "It is illegal in northern Australia."), ("B", "It lowers thermal tolerance in lagoons."), ("C", "It must still be accompanied by broader climate mitigation."), ("D", "It only works on artificial concrete reefs.")],
                       "C", "s4", "第 4 句指出选育无法替代全球温室气体减排（`cannot substitute for global reductions...`），即仍需配合气候治理。"),
                ],
            )
        ],
    },
    {
        "id": "toefl-read-03", "stage": "toefl", "order": 3, "book": "托福自然科学阅读精选",
        "title": "TOEFL Reading Unit 3：Mycorrhizal Networks Beneath Forest Floors",
        "subtitle": "森林地下菌根网络 · 学术词汇与段落功能推理",
        "items": [
            _rc_item(
                "tr3-1", "限时 8 分钟完成托福自然科学学术阅读：", 480,
                [
                    ("s1", "Far from competing in isolation, forest trees exchange carbon, nitrogen, and chemical warning signals through microscopic fungal threads known as mycorrhizae.", "森林树木远非孤立竞争，而是通过被称为菌根的微观真菌丝交换碳、氮及化学预警信号。"),
                    ("s2", "In return for sugars produced by trees via photosynthesis, the fungi supply phosphorus and water extracted from soil pores too fine for tree roots to penetrate.", "作为对树木光合作用所产糖分的回报，真菌提供从树根无法穿透的微小土壤孔隙中汲取的磷和水分。"),
                    ("s3", "Isotope tracing experiments revealed that shaded seedlings thriving under dense canopies often receive supplemental carbon from older sunlit trees.", "同位素追踪实验揭示，在浓密树冠下生长的遮阴幼苗常从阳光充足的老树那里获得补充碳源。"),
                    ("s4", "Some botanists nevertheless urge caution, noting that fungi retain a substantial share of nutrients to advance their own reproductive survival.", "尽管如此，一些植物学家仍呼吁谨慎解读，指出真菌会留存相当比例的养分以服务自身的繁衍生计。"),
                ],
                [
                    _q("q1", "互利机制", "What benefit do trees gain from their partnership with mycorrhizal fungi?",
                       [("A", "Direct protection against forest fires."), ("B", "Access to water and minerals from tiny soil crevices."), ("C", "Increased leaf surface for photosynthesis."), ("D", "Immunity from all insect pests.")],
                       "B", "s2", "第 2 句 `supply phosphorus and water extracted from soil pores too fine for tree roots to penetrate` 对应选项 B。"),
                    _q("q2", "修辞目的", "Why does the author mention botanists' caution in the final sentence?",
                       [("A", "To prove that isotope tracing is scientifically invalid."), ("B", "To qualify the view of fungal networks by showing fungi also act in self-interest."), ("C", "To argue that seedlings grow faster without older trees."), ("D", "To explain how fungi perform photosynthesis.")],
                       "B", "s4", "第 4 句补充了植物学家的审慎观点，说明真菌并非纯粹利他，也会留存养分维持自身繁衍，用于平衡前文观点。"),
                ],
            )
        ],
    },
]


LISTENING_SPEAKING_EXPANSION: list[dict[str, Any]] = [
    {
        "id": "cet4-listen-05", "stage": "cet4", "module": "listening", "order": 5, "book": "四级新闻与讲座精听",
        "title": "CET-4 新闻精听 Unit 5：Nighttime Community Libraries",
        "subtitle": "城市 24 小时社区书房报道 · 三阶盲听 + Earthworm 听写",
        "items": [
            _passage_item(
                "c4l5-p1", "先盲听新闻播报大意，再展开字幕点查重点词汇：",
                [
                    ("More than sixty neighborhood libraries have extended their opening hours until midnight this autumn.", "今年秋天，超过六十家社区图书馆将开放时间延长到了午夜。"),
                    ("Young commuters and graduate students use the quiet desks to prepare for professional certificates after work.", "年轻上班族和研究生在下班后利用这些安静的书桌备考职业证书。"),
                    ("Self-service card readers allow residents to borrow books safely without increasing late-night staffing costs.", "自助刷卡机让居民能够安全借书，同时不增加夜间人力成本。"),
                ],
                [
                    ("commuters", "/kəˈmjuːtərz/", "n. 通勤者，上班族", "Young commuters use the quiet desks."),
                    ("certificates", "/sərˈtɪfɪkəts/", "n. 证书，资格证", "prepare for professional certificates"),
                ],
            ),
            _dictation_item(
                "c4l5-d1", "核心新闻句逐词听写（按 Alt+R 可随时重播）：",
                "Self-service card readers allow residents to borrow books safely.",
                "自助读卡器让居民能够安全地借阅图书。",
                [("residents", "/ˈrezɪdənts/", "n. 居民")],
            ),
        ],
    },
    {
        "id": "ielts-listen-03", "stage": "ielts", "module": "listening", "order": 3, "book": "雅思学术场景精听",
        "title": "IELTS Listening Section 4 Unit 3：Urban Rooftop Beekeeping",
        "subtitle": "城市屋顶养蜂生态讲座 · 学术词汇辨音与逐词精听",
        "items": [
            _passage_item(
                "il3-p1", "按雅思 Section 4 节奏盲听讲座片段，核对英文字幕：",
                [
                    ("Surprisingly, honeybee colonies kept on city rooftops often produce higher yields than hives near single-crop farms.", "令人惊讶的是，养在城市屋顶上的蜜蜂种群产蜜量往往高于单一作物农场附近的蜂箱。"),
                    ("Urban parks and balconies offer diverse blossoms from early spring through late October.", "城市公园和阳台从早春到十月下旬都提供多样化的花源。"),
                    ("However, planners must limit hive density so honeybees do not outcompete wild native pollinators.", "然而，规划人员必须限制蜂箱密度，以免蜜蜂挤压野生本土传粉昆虫的生存空间。"),
                ],
                [
                    ("colonies", "/ˈkɒləniz/", "n. 群体，蜂群", "honeybee colonies kept on city rooftops"),
                    ("pollinators", "/ˈpɒləneɪtərz/", "n. 传粉昆虫/媒介", "wild native pollinators"),
                ],
            ),
            _dictation_item(
                "il3-d1", "雅思高频听写句训练：",
                "Urban parks offer diverse blossoms from early spring.",
                "城市公园从早春起就提供多样的花朵。",
                [("blossoms", "/ˈblɒsəmz/", "n. 花朵，花簇")],
            ),
        ],
    },
    {
        "id": "toefl-listen-03", "stage": "toefl", "module": "listening", "order": 3, "book": "托福校园与学术讲座精听",
        "title": "TOEFL Lecture Unit 3：Roman Concrete & Volcanic Ash",
        "subtitle": "古罗马海港混凝土千年不毁之谜 · 材料科学讲座精听",
        "items": [
            _passage_item(
                "tl3-p1", "盲听托福工程材料学讲座片段并精查生词：",
                [
                    ("Modern steel-reinforced concrete piers typically corrode in seawater within several decades.", "现代钢筋混凝土码头在海水中通常几十年内就会腐蚀。"),
                    ("Yet Roman harbor breakwaters built two thousand years ago have grown stronger under constant wave impact.", "然而两千年前建造的古罗马海港防波堤在海浪持续拍击下反而愈发坚固。"),
                    ("Chemical analysis shows that seawater reacts with volcanic ash in the mortar to grow interlocking mineral crystals.", "化学分析表明，海水与砂浆中的火山灰发生反应，生长出相互咬合的矿物晶体。"),
                ],
                [
                    ("corrode", "/kəˈroʊd/", "v. 腐蚀，侵蚀", "corrode in seawater"),
                    ("mortar", "/ˈmɔːrtər/", "n. 砂浆，灰浆", "volcanic ash in the mortar"),
                ],
            ),
            _dictation_item(
                "tl3-d1", "托福讲座核心结论句听写：",
                "Seawater reacts with volcanic ash to grow mineral crystals.",
                "海水与火山灰发生反应从而生长出矿物晶体。",
                [("volcanic", "/vɒlˈkænɪk/", "adj. 火山的")],
            ),
        ],
    },
    {
        "id": "cet4-speak-02", "stage": "cet4", "module": "speaking", "order": 2, "book": "四六级口语真题跟读",
        "title": "CET-4 口语跟读 Unit 2：Balancing Part-Time Internships & Study",
        "subtitle": "大学生兼职实习与学业平衡 · 波形对比与 Whisper 发音核对",
        "items": [
            _shadow_item(
                "c4s2-1", "先听示范语音节奏，再录音跟读并进行离线发音核对：",
                "A summer internship helps undergraduates apply textbook theories to practical engineering problems.",
                "暑期实习帮助本科生将课本理论应用于实际工程问题。",
                [("internship", "/ˈɪntɜːrnʃɪp/", "n. 实习期，实习岗位")],
            ),
            _shadow_item(
                "c4s2-2", "注意意群停顿与连读：",
                "Setting clear weekly priorities prevents part-time work from interfering with core courses.",
                "设定清晰的每周优先级能防止兼职工作干扰核心课程。",
                [("priorities", "/praɪˈɒrətiz/", "n. 优先事项")],
            ),
        ],
    },
    {
        "id": "toefl-speak-03", "stage": "toefl", "module": "speaking", "order": 3, "book": "托福独立与综合口语示范",
        "title": "TOEFL Speaking Unit 3：Recorded Lectures vs Live Attendance",
        "subtitle": "托福独立口语高分展开句式 · 语速与流利度停顿诊断",
        "items": [
            _shadow_item(
                "ts3-1", "跟读托福口语高分主题句（留意词间连贯度，避免 >0.7s 卡顿）：",
                "Attending live lectures encourages spontaneous questions, whereas recorded videos make it easier to review complex formulas.",
                "参加现场讲座鼓励即兴提问，而录播视频更便于复习复杂公式。",
                [("spontaneous", "/spɒnˈteɪniəs/", "adj. 自发的，即兴的")],
            ),
            _shadow_item(
                "ts3-2", "跟读举例支撑句：",
                "For instance, pausing a statistics recording allows me to verify each step at my own pace.",
                "例如，暂停统计学录播课能让我按自己的节奏核实每一步推导。",
                [("verify", "/ˈverɪfaɪ/", "v. 核实，查证")],
            ),
        ],
    },
]


def build_all(packs_dir: Path) -> dict[str, int]:
    """生成全部扩充语法、阅读、听力与口语课包。"""
    counts = {"grammar": 0, "reading": 0, "listening_speaking": 0}
    for g in GRAMMAR_EXPANSION:
        _write_pack(
            packs_dir,
            {
                "id": g["id"],
                "version": "1.0.0",
                "stage": g["stage"],
                "module": "grammar",
                "book": g["book"],
                "unit_order": g["order"],
                "title": g["title"],
                "subtitle": g["subtitle"],
                "items": g["items"],
            },
        )
        counts["grammar"] += 1

    for r in READING_EXPANSION:
        _write_pack(
            packs_dir,
            {
                "id": r["id"],
                "version": "1.0.0",
                "stage": r["stage"],
                "module": "reading",
                "book": r["book"],
                "unit_order": r["order"],
                "title": r["title"],
                "subtitle": r["subtitle"],
                "items": r["items"],
            },
        )
        counts["reading"] += 1

    for ls in LISTENING_SPEAKING_EXPANSION:
        _write_pack(
            packs_dir,
            {
                "id": ls["id"],
                "version": "1.0.0",
                "stage": ls["stage"],
                "module": ls["module"],
                "book": ls["book"],
                "unit_order": ls["order"],
                "title": ls["title"],
                "subtitle": ls["subtitle"],
                "items": ls["items"],
            },
        )
        counts["listening_speaking"] += 1

    return counts


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "content" / "packs"
    res = build_all(target)
    print("Generated expansion packs:", res)
