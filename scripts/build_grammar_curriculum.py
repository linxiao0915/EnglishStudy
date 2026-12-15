"""小学全阶段 6 讲语法与四六级/雅思托福 10 讲系统语法与长难句课程生成器。"""

from __future__ import annotations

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
    """构造单道语法微课与即时小测条目（支持公式卡、避坑提示与长难句交互剥离片段）。"""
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


PRIMARY_GRAMMAR_UNITS: list[dict[str, Any]] = [
    {
        "id": "primary-grammar-03",
        "order": 3,
        "title": "小学语法 Unit 3：名词单复数与冠词 a / an / the",
        "subtitle": "可数名词复数变化 · a/an 辨析 · 特指 the",
        "items": [
            _g_item(
                "pg3-1",
                "掌握元音音素开头用 an、辅音音素开头用 a 的核心原则",
                "不定冠词 a 与 an 的区别",
                "看单词读音的第一个音素（不是字母！）：元音音素开头用 an（an apple, an eraser, an hour）；辅音音素开头用 a（a book, a university）。",
                [("I have an eraser and a ruler.", "我有一块橡皮和一把尺子。", "eraser /ɪ/ 元音音素 → an"), ("It takes an hour.", "这需要一小时。", "hour 中 h 不发音 → an")],
                "选出正确填空：There is ___ orange on the desk.",
                [("a", "a"), ("an", "an"), ("the", "the")],
                "an",
                "orange 以元音音素 /ɒ/ 开头且首次泛指提到，用 an。",
            ),
            _g_item(
                "pg3-2",
                "掌握常见可数名词复数变化规律",
                "名词复数加 -s / -es / 变 y 为 i 加 -es",
                "一般直接加 -s；以 s/x/sh/ch 结尾加 -es（box → boxes）；辅音字母 + y 结尾变 y 为 i 加 -es（story → stories）。",
                [("Two boxes of crayons.", "两盒蜡笔。", "box → boxes"), ("Three English stories.", "三个英语故事。", "story → stories")],
                "选出正确复数形式：We have five new ___ in the bag.",
                [("boxs", "boxs"), ("boxes", "boxes"), ("box", "box")],
                "boxes",
                "box 以 x 结尾，变复数必须加 -es → boxes。",
            ),
        ],
    },
    {
        "id": "primary-grammar-04",
        "order": 4,
        "title": "小学语法 Unit 4：现在进行时（be + V-ing）",
        "subtitle": "正在进行的动作 · V-ing 变化规律",
        "items": [
            _g_item(
                "pg4-1",
                "掌握标志词 now / look / listen 对应的现在进行时结构",
                "现在进行时公式：am / is / are + 动词-ing",
                "表示此刻正在发生的动作，绝对不能漏掉前面的 Be 动词！",
                [("Look! The girl is reading a book.", "看！那个女孩正在读书。", "is + reading"), ("We are listening to English now.", "我们现在正在听英语。", "are + listening")],
                "选出正确填空：Listen! The birds ___ in the tree.",
                [("sing", "sing"), ("is singing", "is singing"), ("are singing", "are singing")],
                "are singing",
                "Listen! 提示动作正在进行，主语 The birds 为复数，用 are singing。",
            ),
        ],
    },
    {
        "id": "primary-grammar-05",
        "order": 5,
        "title": "小学语法 Unit 5：一般过去时（过去发生的事）",
        "subtitle": "yesterday / last week · 规则 -ed 与高频不规则动词",
        "items": [
            _g_item(
                "pg5-1",
                "掌握过去时间标志词与动词过去式",
                "一般过去时（动词变为过去式）",
                "看到 yesterday, last weekend, two days ago，动词必须用过去式：规则加 -ed（played, visited），常见不规则需牢记（go → went, buy → bought, eat → ate）。",
                [("I visited the library yesterday.", "我昨天去了图书馆。", "visit → visited"), ("She went to the park last Sunday.", "她上周日去了公园。", "go → went")],
                "选出正确填空：Tom ___ a new schoolbag yesterday.",
                [("buy", "buy"), ("buys", "buys"), ("bought", "bought")],
                "bought",
                "yesterday 表示过去，buy 的不规则过去式为 bought。",
            ),
        ],
    },
    {
        "id": "primary-grammar-06",
        "order": 6,
        "title": "小学语法 Unit 6：一般将来时与时间介词 in / on / at",
        "subtitle": "will / be going to + 动词原形 · 介词口诀",
        "items": [
            _g_item(
                "pg6-1",
                "掌握时间介词 in / on / at 的经典口诀",
                "in 年月季、on 具体某天、at 时刻点",
                "in 用在年/月/季节/早中晚（in May, in the morning）；on 用在星期/具体某一天（on Monday, on June 1st）；at 用在具体钟点（at 7:30）。",
                [("We have English class on Monday.", "我们周一有英语课。", "星期用 on"), ("I get up at seven o'clock.", "我七点起床。", "时刻用 at")],
                "选出正确介词：My birthday is ___ October 5th.",
                [("in", "in"), ("on", "on"), ("at", "at")],
                "on",
                "October 5th 是具体某一天，介词必须用 on。",
            ),
        ],
    },
]

EXAM_GRAMMAR_UNITS: list[dict[str, Any]] = [
    {
        "id": "exam-grammar-02",
        "order": 2,
        "title": "进阶语法 Unit 2：五大基本简单句型与长难句找主干",
        "subtitle": "旋元佑单句逻辑 · SV / SVP / SVO / SVOO / SVOC · 剥离介词短语抓主谓一致",
        "items": [
            _g_item(
                "eg2-1",
                "学会在长难句中剥离“介词短语/插入语”，锁定真正的主语和谓语动词",
                "主干提取法：先划掉介词短语与双逗号插入语",
                "英文长句再长，核心骨架也离不开五种基本句型（SV / SVP / SVO / SVOO / SVOC）。介词短语（of/with/in/from...）永远不能作主语或谓语。",
                [
                    ("The impact (of digital tools) (on young learners) remains debated.", "数字工具对年轻学习者的影响仍存争议。", "主干仅：The impact remains debated. (SVP)"),
                    ("Professor Lin, along with her assistants, conducts longitudinal studies.", "林教授和她的助手们一起开展纵向研究。", "双逗号插入语不改变单数主语"),
                ],
                "找出主谓一致正确选项：A growing body of evidence from recent studies ___ that regular review beats cramming.",
                [("suggest", "suggest"), ("suggests", "suggests"), ("suggesting", "suggesting")],
                "suggests",
                "划掉介词短语 of evidence 和 from recent studies 后，核心主语是单数 A growing body，谓语用单数 suggests。",
                formula="Core = Subject (名词核心) + Finite Verb (唯一限定谓语) + Object / Complement",
                pitfall="看到 studies 是复数就误选 suggest 是四六级最高频陷阱！务必先括号剥离 of / from 介词短语。",
                chunks=[
                    {"text": "A growing body", "role": "subject", "label": "核心主语"},
                    {"text": "of evidence from recent studies", "role": "modifier", "label": "介词短语定语"},
                    {"text": "suggests", "role": "verb", "label": "主句谓语"},
                    {"text": "that regular review beats cramming.", "role": "clause", "label": "宾语从句"},
                ],
            ),
            _g_item(
                "eg2-2",
                "区分双宾语（SVOO）与宾语补足语（SVOC），写对雅思/托福高分句型",
                "SVOO（给某人某物）vs SVOC（使某物变成某状态）",
                "判断方法：在后面两个成分之间加上 be 动词。如果语义通顺（如 the task is manageable），就是 SVOC 宾补结构；如果不通顺（如 students is feedback），就是 SVOO 双宾语。",
                [
                    ("Spaced repetition makes vocabulary retention effortless.", "间隔重复让词汇记忆变得轻松。", "retention is effortless → SVOC"),
                    ("The mentor offered the candidate constructive feedback.", "导师给了考生建设性反馈。", "candidate ≠ feedback → SVOO"),
                ],
                "选出符合 SVOC 结构的地道表达：Consistent listening practice will make complex lectures much easier ___.",
                [("understand", "understand"), ("to understand", "to understand"), ("understanding", "understanding")],
                "to understand",
                "make + 宾语 + adj. + to do 是高频 SVOC 句型，不定式用主动形式表被动含义（easier to understand）。",
                formula="SVOC: make / find / consider / keep + O + (adj. / n. / to do / doing / done)",
                pitfall="雅思写作常写 make students can understand（双谓语错误！），应改为 make it easier for students to understand。",
            ),
        ],
    },
    {
        "id": "exam-grammar-03",
        "order": 3,
        "title": "进阶语法 Unit 3：16 种时态底层矩阵与学术被动语态",
        "subtitle": "时间（过/现/将/过将）× 状态（一般/进行/完成/完成进行）· 考场高频 8 大时态",
        "items": [
            _g_item(
                "eg3-1",
                "掌握完成时核心视角：站在“参照时间点”回头看之前发生的动作",
                "现在完成时（have done）vs 过去完成时（had done）",
                "时态 = 时间轴位置 × 动作状态。since + 过去时间点连接过去与现在，用现在完成时；by the time + 过去动作，表示“在过去某点之前已完成”，用过去完成时 had done。",
                [
                    ("By the time the exam began, she had finished three mock papers.", "到考试开始时，她已经做完了三套模拟卷。", "过去的过去 → had finished"),
                    ("Since 2020, remote education has reshaped university classrooms.", "自2020年以来，远程教育重塑了大学课堂。", "持续至今 → has reshaped"),
                ],
                "选出最佳选项：Since the platform launched last year, thousands of learners ___ their vocabulary daily.",
                [("review", "review"), ("reviewed", "reviewed"), ("have reviewed", "have reviewed")],
                "have reviewed",
                "Since + 过去时间从句表示从过去持续到现在，主句必须用现在完成时 have reviewed。",
                formula="现在完成: have/has + done | 过去完成: had + done | 将来完成: will have + done",
                pitfall="看到 last year 就误选一般过去时 reviewed！last year 在 since 从句里，主句动作一直持续到现在。",
            ),
            _g_item(
                "eg3-2",
                "区分完成进行时（have been doing）与学术写作客观被动语态",
                "现在完成进行时（强调动作仍在进行）与学术被动句（be + done）",
                "have been doing 强调从过去开始、一直持续到现在且尚未停止的动作；雅思/托福学术写作中，当动作执行者不重要或需保持客观时，优先使用被动语态（has been widely recognized that...）。",
                [
                    ("Scientists have been monitoring Arctic ice loss for decades.", "几十年来科学家一直在监测北极冰层融化。", "至今仍在持续 → have been doing"),
                    ("It has been widely acknowledged that early phonics aids reading.", "人们普遍认为早期自然拼读有助于阅读。", "学术客观被动句"),
                ],
                "选出最佳选项：Over the past decade, significant progress ___ in automated speech recognition.",
                [("made", "made"), ("has made", "has made"), ("has been made", "has been made")],
                "has been made",
                "Over the past decade 对应现在完成时，且主语 progress 与 make 为被动关系（被取得进展），故用 has been made。",
                formula="完成被动: have/has + been + done | 情态被动: should/must/can + be + done",
                pitfall="千万别把无生命的抽象名词（progress / measures / efforts）写成主动语态 has made！",
            ),
        ],
    },
    {
        "id": "exam-grammar-04",
        "order": 4,
        "title": "进阶语法 Unit 4：定语从句全解（关系代词 vs 关系副词）",
        "subtitle": "that / which / who / whose vs where / when / why · 介词 + which · 非限制性定语从句",
        "items": [
            _g_item(
                "eg4-1",
                "彻底区分 which 和 where：看定语从句内部缺不缺主语或宾语",
                "从句缺主/宾用关系代词（which/that）；成分完整用关系副词（where/when/why）",
                "不要看到地点词就无脑选 where！如果从句中动词缺宾语（如 we visited ___），必须选 which/that；如果从句主谓宾完整（如 we studied English），才选 where。",
                [
                    ("The library where we studied is open late.", "我们学习的那座图书馆开到很晚。", "studied 不缺宾语 → where"),
                    ("The library which we visited yesterday is huge.", "我们昨天参观的图书馆很大。", "visited 缺宾语 → which"),
                ],
                "选出最佳选项：We need to build a learning environment ___ students feel comfortable making mistakes.",
                [("which", "which"), ("where", "where"), ("that", "that")],
                "where",
                "从句 students feel comfortable making mistakes 主系表结构完整，表示“在这个环境里”，用关系副词 where（= in which）。",
                formula="先行词(抽象地点 situation/case/stage/environment) + where (= in which) + 完整从句",
                pitfall="雅思/四六级常考抽象地点词（situation, context, stage, point），后面从句完整时照样用 where！",
            ),
            _g_item(
                "eg4-2",
                "掌握非限制性定语从句（逗号 + which）与介词 + which 结构",
                "逗号 + which 指代整个主句；介词提前后只能用 which / whom（绝不用 that）",
                "在雅思/托福写作中，用 `, which + 单数动词` 评价前半句的整体结果，是快速提升句式多样性的利器。",
                [
                    ("He reviews flashcards on the subway, which saves him 30 minutes daily.", "他在地铁上刷词卡，这每天为他节省30分钟。", "which 指代前面整件事，谓语用单数 saves"),
                    ("The framework on which this platform relies is lightweight.", "本平台依赖的框架非常轻量。", "rely on → on which"),
                ],
                "选出正确选项：Many commuters listen to podcasts during rush hour, ___ turns idle time into productive input.",
                [("that", "that"), ("which", "which"), ("what", "what")],
                "which",
                "非限制性定语从句（逗号后）绝不能用 that，也不能用 what；指代前文整件事必须用 which。",
                formula="主句, which + 单数谓语...（指代前句整体） | 名词 + 介词 + which/whom",
                pitfall="逗号后面绝不能写 `, that...`！这是中国考生在四六级和雅思写作中最常见的扣分点之一。",
            ),
        ],
    },
    {
        "id": "exam-grammar-05",
        "order": 5,
        "title": "进阶语法 Unit 5：名词性从句（主/宾/表/同位语从句）",
        "subtitle": "that vs what 高频考点 · 同位语从句 vs 定语从句 · 形式主语 It is + adj. + that...",
        "items": [
            _g_item(
                "eg5-1",
                "一秒分清名词性从句中的 that 与 what",
                "that 只起连接作用不充当成分；what 必须充当主语/宾语/表语",
                "what = the thing(s) that，既引导从句又在从句里担任核心成分；that 引导名词性从句时从句本身已经意思完整不缺成分。",
                [
                    ("What matters most is daily consistency.", "最重要的是每天坚持。", "what 在主语从句中作主语"),
                    ("That he passed CET-6 surprised everyone.", "他过了六级让所有人都很惊讶。", "从句完整，that 仅引导"),
                ],
                "选出最佳选项：___ distinguishes high scorers from average test takers is how effectively they review errors.",
                [("That", "That"), ("What", "What"), ("Which", "Which")],
                "What",
                "主语从句动词 distinguishes 缺少主语，必须用 What 引导并充当主语。",
                formula="What + (缺主/宾/表的从句) + 单数谓语 | That + (完整从句) + 单数谓语",
                pitfall="看到句首主语从句不要盲目套 That！先检查从句里面有没有缺主语或宾语。",
            ),
            _g_item(
                "eg5-2",
                "看懂托福/雅思高频“同位语从句”，不再和定语从句混淆",
                "抽象名词（fact / evidence / belief / hypothesis）+ that + 完整句子 = 同位语从句",
                "同位语从句用来解释前面抽象名词的“具体内容”，that 在从句中不作任何成分且不能省；而定语从句中的 that 在从句中充当主语或宾语。",
                [
                    ("The hypothesis that sleep consolidates memory has been confirmed.", "睡眠能巩固记忆这一假设已被证实。", "that 后句子完整，解释 hypothesis 的内容"),
                ],
                "选出最佳选项：There is compelling evidence ___ spaced repetition dramatically lowers the forgetting curve.",
                [("which", "which"), ("what", "what"), ("that", "that")],
                "that",
                "从句 spaced repetition dramatically lowers the forgetting curve 主谓宾完整，解释 evidence 的具体内容，是同位语从句，只能用 that。",
                formula="evidence / fact / notion / consensus + that + 完整陈述句",
                pitfall="同位语从句不能用 which 引导！看到 evidence/fact 后面句子完整，果断选 that。",
                chunks=[
                    {"text": "The hypothesis", "role": "subject", "label": "核心主语"},
                    {"text": "that sleep consolidates memory", "role": "clause", "label": "同位语从句（解释假设内容）"},
                    {"text": "has been confirmed.", "role": "verb", "label": "主句谓语"},
                ],
            ),
        ],
    },
    {
        "id": "exam-grammar-06",
        "order": 6,
        "title": "进阶语法 Unit 6：状语从句九大逻辑关系（阅读定位与写作高分）",
        "subtitle": "让步（although/while/whereas）· 条件（unless/provided that）· 结果（so...that）",
        "items": [
            _g_item(
                "eg6-1",
                "掌握雅思/四六级阅读中高频转折让步词 while 与 although 的用法",
                "Although / While 不能与 but 连用；While 放句首常表“尽管”",
                "英文中一个复合句只需一个连词，绝不能出现 Although... but...。While 位于句首时在学术文章中 80% 翻译为“尽管、虽然”；放句中常表对比“而”。",
                [
                    ("While AI tools are convenient, active recall remains irreplaceable.", "尽管 AI 工具很方便，但主动回忆依然不可替代。", "While 放句首表让步，后半句不加 but"),
                    ("Print books foster deep focus, whereas short videos fragment attention.", "纸质书培养深度专注，而短视频割裂注意力。", "whereas 精准对比"),
                ],
                "选出最佳选项：___ technology makes information easier to access, deep comprehension still requires focused reading.",
                [("Because", "Because"), ("While", "While"), ("Unless", "Unless")],
                "While",
                "前后两句为明显转折让步关系（获取信息更容易 vs 深度理解仍需专注阅读），应选 While。",
                formula="While / Although / Even though + 让步句, 主句（绝不加 but）",
                pitfall="阅读定位技巧：看到 While / Although / Despite，真正作者想强调的观点一定在后半句主句里！",
            ),
            _g_item(
                "eg6-2",
                "掌握条件状语从句高频替换词（unless / provided that / as long as）",
                "unless = if...not（除非）；主将从现原则",
                "在条件与时间状语从句中，从句用一般现在时表将来（主将从现）。写作中用 unless 和 provided that 替换千篇一律的 if，立刻提升语法档次。",
                [
                    ("You will not retain new words unless you review them in context.", "除非你在语境中复习，否则记不住新词。", "unless = if...not"),
                ],
                "选出最佳选项：Online courses can be highly effective, ___ learners maintain strict self-discipline.",
                [("unless", "unless"), ("provided that", "provided that"), ("although", "although")],
                "provided that",
                "语义为“前提是学习者保持高度自律”，provided that（= if / on condition that）最贴切。",
                formula="主句(将来/情态) + unless / provided that / as long as + 从句(一般现在时)",
                pitfall="unless 本身含否定，后面从句不要再叠加否定词 unless you don't！",
            ),
        ],
    },
    {
        "id": "exam-grammar-07",
        "order": 7,
        "title": "进阶语法 Unit 7：非谓语动词降维法（to do / doing / done）",
        "subtitle": "旋元佑简化子句核心 · 表目的 to do · 主动进行 doing · 被动完成 done · 独立主格",
        "items": [
            _g_item(
                "eg7-1",
                "把非谓语动词看作“从句的缩写”：一秒判断 to do / doing / done",
                "to do（将来/目的）· doing（主动/进行）· done（被动/完成）",
                "一个英文简单句只能有一个谓语动词，其余动词必须“降维”为非谓语。判断步骤：先找逻辑主语（通常是主句主语或被修饰的名词）→ 看主被动与时间关系。",
                [
                    ("To achieve a Band 7 in IELTS, she practices speaking every morning.", "为了雅思拿到 7 分，她每天早上练口语。", "目的状语 → To achieve"),
                    ("The vocabulary list compiled by teachers is concise.", "老师们编写的词表很精炼。", "list 被 compile → compiled"),
                ],
                "选出最佳选项：___ the gap between passive reading and active speaking, learners should shadow authentic audio.",
                [("Bridging", "Bridging"), ("Bridged", "Bridged"), ("To bridge", "To bridge")],
                "To bridge",
                "句首表达明确目的（“为了弥合被动阅读与主动口语之间的鸿沟”），用不定式 To bridge。",
                formula="判断口诀：无连词两动词 → 必有一非谓；目的 to do / 主动 doing / 被动 done",
                pitfall="看到句首逗号前的动词，务必拿主句主语去验证主动还是被动！例如 Faced with pressure, he...（人是被面对压力）。",
            ),
            _g_item(
                "eg7-2",
                "读懂雅思/考研高频“过去分词后置定语”与“with 复合结构/独立主格”",
                "名词 + done（被……的）与 with + 宾语 + doing/done",
                "当“名词 + 动词-ed”紧跟在主语后面，而句尾还有另一个真正谓语时，前面那个 -ed 绝不是过去时谓语，而是过去分词后置定语！",
                [
                    ("Policies designed to reduce traffic often boost public transit.", "旨在减少拥堵的政策往往会促进公共交通。", "designed... 是后置定语，真正谓语是 boost"),
                    ("With remote work becoming mainstream, urban housing patterns are shifting.", "随着远程办公成为主流，城市居住格局正在转变。", "with + O + doing 伴随状语"),
                ],
                "在句子 `Data collected from 500 participants reveals a clear trend.` 中，主句真正的谓语动词是？",
                [("collected", "collected"), ("participants", "participants"), ("reveals", "reveals")],
                "reveals",
                "collected from 500 participants 是过去分词短语作后置定语修饰 Data，真正的主谓主干是 Data reveals a clear trend。",
                formula="Subject + [done + 介词短语 (后置定语)] + Finite Verb (真谓语)",
                pitfall="长难句最大障眼法：把过去分词后置定语误当成一般过去时谓语！记住：看到 behind/by/from/in 跟着 -ed，大概率是定语不是谓语。",
                chunks=[
                    {"text": "Data", "role": "subject", "label": "核心主语"},
                    {"text": "collected from 500 participants", "role": "modifier", "label": "过去分词后置定语"},
                    {"text": "reveals", "role": "verb", "label": "主句真谓语"},
                    {"text": "a clear trend.", "role": "object", "label": "核心宾语"},
                ],
            ),
        ],
    },
    {
        "id": "exam-grammar-08",
        "order": 8,
        "title": "进阶语法 Unit 8：虚拟语气与情态动词表推测",
        "subtitle": "if 三类事实相反虚拟 · suggest / essential 虚拟 · should have done 遗憾推测",
        "items": [
            _g_item(
                "eg8-1",
                "掌握建议/要求类动词与形容词后 that 从句的 (should) + 动词原形虚拟",
                "一坚持(insist)、二命令(order/command)、三建议(suggest/advise/recommend)、四要求(require/request/demand/ask)",
                "上述动词及对应形容词（essential, vital, imperative, urgent）后的 that 从句，谓语用 (should) + 动词原形，考试常省去 should 直接考原形或 be。",
                [
                    ("The tutor recommended that every student keep a mistake log.", "导师建议每位学生都记错题本。", "recommended that + 原形 keep"),
                    ("It is vital that privacy be protected locally.", "在本地保护隐私至关重要。", "It is vital that + (should) be"),
                ],
                "选出最佳选项：It is essential that the backup archive ___ verified before overwriting local data.",
                [("is", "is"), ("be", "be"), ("was", "was")],
                "be",
                "It is essential that... 引导虚拟主语从句，谓语用 (should) + 动词原形，故填 be。",
                formula="suggest / recommend / insist / essential / vital + that + S + (should) + V原形",
                pitfall="注意 suggest 表“暗示、表明”时不用虚拟（如 The data suggests that he is right）；只有表“建议”时才用虚拟！",
            ),
            _g_item(
                "eg8-2",
                "掌握与过去/现在事实相反的 if 虚拟条件句与倒装省略",
                "时态整体往“过去退一格”原则",
                "与现在事实相反：if + 过去式(were), 主句 would/could + 原形；与过去事实相反：if + had done, 主句 would/could have done。书面语可省略 if 并把 Were/Had/Should 提前倒装。",
                [
                    ("Had they started reviewing earlier, they would have passed easily.", "如果他们早点开始复习，早就轻松通过了。", "Had they... = If they had..."),
                ],
                "选出最佳选项：If she ___ the grammar structure carefully, she would not have misread the passage.",
                [("analyzed", "analyzed"), ("had analyzed", "had analyzed"), ("has analyzed", "has analyzed")],
                "had analyzed",
                "主句 would not have misread 表明是对过去事实的虚拟，if 从句必须用过去完成时 had analyzed。",
                formula="对现在虚拟: If did/were, would do | 对过去虚拟: If had done, would have done",
                pitfall="遇到句首 Had / Were / Should 开头且没有问号，99% 是省略 if 的虚拟倒装句！",
            ),
        ],
    },
    {
        "id": "exam-grammar-09",
        "order": 9,
        "title": "进阶语法 Unit 9：倒装句、强调句与分隔结构",
        "subtitle": "Not only...but also 部分倒装 · Only + 状语倒装 · It is...that... 强调句",
        "items": [
            _g_item(
                "eg9-1",
                "掌握否定副词 / Only + 状语置于句首时的部分倒装规则",
                "Not only / Never / Seldom / Rarely / Only + 状语放句首 → 助动词提前",
                "把一般疑问句语序（do/does/did/can/has 提前到主语前）用于主句即可；注意 Not only...but also... 只倒装前半句，后半句保持正常语序。",
                [
                    ("Not only does shadowing improve pronunciation, but it also sharpens listening.", "跟读不仅改善发音，还能磨砺听力。", "Not only + does + 主语 + 原形"),
                    ("Never before have learners had such rich open-source tools.", "学习者从未拥有过如此丰富的开源工具。", "Never + have + 主语 + done"),
                ],
                "选出最佳选项：Only through consistent daily input ___ real fluency in a foreign language.",
                [("you can develop", "you can develop"), ("can you develop", "can you develop"), ("you develop", "you develop")],
                "can you develop",
                "Only + 介词状语 through consistent daily input 位于句首，主句必须部分倒装，情态动词 can 提到主语 you 前。",
                formula="Not only / Never / Seldom / Only + 状语 + 助动词/情态动词 + 主语 + 动词",
                pitfall="Only 修饰主语本身（如 Only he knows the truth）时不倒装！只有 Only 修饰状语放句首才倒装。",
            ),
            _g_item(
                "eg9-2",
                "一秒识别 It is/was ... that ... 强调句（与主语从句区分）",
                "去掉 It is ... that 后，剩下部分依然是完整句子 → 就是强调句",
                "强调句可以强调主语、宾语或状语（不能直接强调谓语动词）。写作中用来突出核心论点或原因（It is daily consistency that...）非常加分。",
                [
                    ("It is active recall rather than passive rereading that builds memory.", "建立记忆的正是主动回忆，而不是被动重读。", "去掉 It is...that 后句子完整"),
                ],
                "选出正确填空：It was not until she started speaking aloud ___ she noticed her pronunciation habits.",
                [("when", "when"), ("that", "that"), ("which", "which")],
                "that",
                "固定高分句型 It is/was not until ... that ...（直到……才……），强调时间状语，连接词必须用 that（绝不能用 when）。",
                formula="It is/was + [被强调部分] + that/who + 句子其余部分",
                pitfall="看到 not until 里有时间，极容易误选 when！记住强调句的骨架永远是 It is/was ... that ...。",
            ),
        ],
    },
    {
        "id": "exam-grammar-10",
        "order": 10,
        "title": "进阶语法 Unit 10：四六级 / 雅思托福长难句四步拆解实战",
        "subtitle": "一找谓语 → 二圈连词与非谓语 → 三括号剥修饰 → 四提主干精准翻译",
        "items": [
            _g_item(
                "eg10-1",
                "综合运用四步拆解法读懂 35 词以上的学术长难句（定语从句 + 宾语从句 + 插入非谓语）",
                "长难句四步拆解法（谓语定核心，括号剥修饰，主干定句意）",
                "面对超长句：1）圈出所有连词与引导词（that/which/who/although）；2）把从句、介词短语、分词短语装进括号；3）剩下唯一没进括号的主谓宾就是全句核心意思！",
                [
                    (
                        "Researchers [who tracked adult learners over two years] found [that consistent listening practice, (combined with spaced repetition), yields far higher retention than cramming].",
                        "追踪成人学习者两年的研究人员发现：持续听力训练结合间隔重复，比突击背诵带来高得多的记忆保持率。",
                        "全句主干：Researchers found that practice yields higher retention.",
                    )
                ],
                "在上面长难句中，主句的核心谓语动词是哪一个？",
                [("tracked", "tracked"), ("found", "found"), ("combined", "combined"), ("yields", "yields")],
                "found",
                "tracked 在 who 定语从句里，combined 是过去分词作修饰，yields 在 that 宾语从句里；主句核心主谓是 Researchers found。",
                formula="主干 = Researchers (S) + found (V) + that... (O)",
                pitfall="不要逐词从左往右硬译！先找到主句谓语 found，确认“谁发现了什么”，再把修饰成分逐层还原。",
                chunks=[
                    {"text": "Researchers", "role": "subject", "label": "主句主语"},
                    {"text": "who tracked adult learners over two years", "role": "clause", "label": "who 定语从句"},
                    {"text": "found", "role": "verb", "label": "主句谓语"},
                    {"text": "that consistent listening practice", "role": "clause", "label": "宾语从句主语"},
                    {"text": ", combined with spaced repetition,", "role": "modifier", "label": "过去分词插入语"},
                    {"text": "yields far higher retention than cramming.", "role": "clause", "label": "宾语从句谓宾"},
                ],
            ),
            _g_item(
                "eg10-2",
                "攻克雅思/托福阅读高频“形式主语 + 同位语/后置定语 + 状语从句”超长句",
                "多层嵌套长难句：先按逗号与从属连词切块，再逐层还原",
                "遇到 While/Although 引导的长让步句，先在主句逗号处“一刀切开”：前半句说让步背景，后半句才是作者真正核心观点。",
                [
                    (
                        "While digital dictionaries offer instant definitions, studies conducted across multiple universities demonstrate that learners who infer meaning from context retain vocabulary far longer.",
                        "尽管电子词典提供即时释义，但多所大学开展的研究表明，从语境中推断词义的学习者记住词汇的时间要长得多。",
                        "主句主干：studies demonstrate that learners retain vocabulary longer.",
                    )
                ],
                "在上面长难句中，真正承载作者核心结论的主句主干是？",
                [
                    ("a", "digital dictionaries offer instant definitions"),
                    ("b", "studies demonstrate that learners retain vocabulary far longer"),
                    ("c", "studies conducted across multiple universities"),
                ],
                "b",
                "While 引导让步状语从句只是背景铺垫；conducted... 是过去分词后置定语；核心主干是 studies demonstrate that learners retain vocabulary far longer。",
                formula="While [背景从句], [主语 + 过去分词定语] + demonstrate + that [核心结论]",
                pitfall="雅思/四六级阅读主旨题常把 While 从句里的内容做成干扰项！作者真正支持的观点在主句。",
                chunks=[
                    {"text": "While digital dictionaries offer instant definitions,", "role": "clause", "label": "While 让步状语从句"},
                    {"text": "studies", "role": "subject", "label": "主句主语"},
                    {"text": "conducted across multiple universities", "role": "modifier", "label": "过去分词后置定语"},
                    {"text": "demonstrate", "role": "verb", "label": "主句谓语"},
                    {"text": "that learners", "role": "clause", "label": "宾语从句主语"},
                    {"text": "who infer meaning from context", "role": "modifier", "label": "who 定语从句"},
                    {"text": "retain vocabulary far longer.", "role": "clause", "label": "宾语从句谓宾"},
                ],
            ),
        ],
    },
]


def write_grammar_units(packs_dir: Path) -> int:
    """写出小学 6 讲补齐单元与四六级/雅思 10 讲长难句完整单元。"""
    count = 0
    for u in PRIMARY_GRAMMAR_UNITS:
        pack_dir = packs_dir / u["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": u["id"],
            "version": "1.0.0",
            "stage": "primary",
            "module": "grammar",
            "book": "小学全阶段语法 6 讲",
            "unit_order": u["order"],
            "title": u["title"],
            "subtitle": u["subtitle"],
            "items": u["items"],
        }
        (pack_dir / "lesson.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        count += 1

    for u in EXAM_GRAMMAR_UNITS:
        pack_dir = packs_dir / u["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": u["id"],
            "version": "2.0.0",
            "stage": "cet6",
            "module": "grammar",
            "book": "四六级 / 雅思托福语法与长难句 10 讲",
            "unit_order": u["order"],
            "title": u["title"],
            "subtitle": u["subtitle"],
            "items": u["items"],
        }
        (pack_dir / "lesson.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        count += 1
    return count


def main() -> None:
    """执行语法课程生成。"""
    packs_dir = Path(__file__).resolve().parents[1] / "content" / "packs"
    total = write_grammar_units(packs_dir)
    print(f"Generated {total} full grammar & long-sentence units.")


if __name__ == "__main__":
    main()
