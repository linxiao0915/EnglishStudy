"""小学与四六级/雅思托福系统性「听力精听 + 口语跟读」成套课程生成器。

补齐平台听说短板：
- 小学情景听力 6 讲（校园、家庭、餐饮、动物、四季天气、周末出行）
- 四六级 / 雅思 / 托福精听与逐词听写 8 讲（校园新闻、人工智能、城市生态、数字经济、学术导览、海洋生物、认知心理学、天文学讲座）
- 小学日常口语交际 6 讲（问候介绍、礼貌求助、点餐喜好、问路指引、天气穿搭、假期计划）
- 四六级 / 雅思 Part 1-3 / 托福独立口语 8 讲（高频真题级话题示范与跟读复述）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _passage_item(
    item_id: str,
    prompt: str,
    sentences: list[tuple[str, str]],
    key_words: list[tuple[str, str, str, str]],
) -> dict[str, Any]:
    """构造三阶精听与任意词点读条目（支持整段连播与单句音频）。"""
    full_en = " ".join(en for en, _ in sentences)
    return {
        "id": item_id,
        "type": "passage_tap_word",
        "prompt": prompt,
        "tts_text": full_en,
        "sentences": [
            {"id": f"{item_id}-s{i+1}", "text": en, "translation": cn}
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
    """构造 Earthworm 风格逐词槽听写条目。"""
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


def _shadow_item(
    item_id: str,
    prompt: str,
    text: str,
    translation: str,
    vocab: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """构造带双轨波形对比与离线发音核对的单句跟读条目。"""
    return {
        "id": item_id,
        "type": "sentence_shadow",
        "prompt": prompt,
        "tts_text": text,
        "text": text,
        "translation": translation,
        "vocab": [
            {"word": w, "phonetic": ph, "meaning": m, "source_sentence": text}
            for w, ph, m in (vocab or [])
        ],
    }


PRIMARY_LISTENING_UNITS: list[dict[str, Any]] = [
    {
        "id": "primary-listen-02",
        "order": 2,
        "title": "小学情景听力 Unit 2：My Warm Family（我的家庭）",
        "subtitle": "三阶精听（盲听 → 英文 → 双语）+ 逐词听写家庭成员与职业",
        "items": [
            _passage_item(
                "pl2-p1",
                "先盲听两遍短文，再切换查看英文字幕，点击任意不认识的单词即可查词：",
                [
                    ("There are four people in my happy family.", "我幸福的家里有四口人。"),
                    ("My father is a doctor and he works in a busy hospital.", "我爸爸是一名医生，他在一家繁忙的医院工作。"),
                    ("My mother is an English teacher who loves reading stories.", "我妈妈是一名喜欢读故事的英语老师。"),
                ],
                [("hospital", "/ˈhɒspɪtl/", "n. 医院", "He works in a busy hospital.")],
            ),
            _dictation_item(
                "pl2-d1",
                "听录音，在词槽中逐词敲出你听到的句子：",
                "My mother is an English teacher.",
                "我的妈妈是一名英语老师。",
                [("teacher", "/ˈtiːtʃər/", "n. 老师")],
            ),
        ],
    },
    {
        "id": "primary-listen-03",
        "order": 3,
        "title": "小学情景听力 Unit 3：Healthy Meals & Fruit（一日三餐）",
        "subtitle": "早餐与水果词汇精听 · 礼貌表达喜好",
        "items": [
            _passage_item(
                "pl3-p1",
                "盲听猜测小主人公早餐吃了什么，再点词核对：",
                [
                    ("Breakfast is the most important meal of the day.", "早餐是一天中最重要的一餐。"),
                    ("I usually drink warm milk and eat two eggs every morning.", "我每天早上通常喝温牛奶、吃两个鸡蛋。"),
                    ("Fresh apples and bananas keep us strong and healthy.", "新鲜的苹果和香蕉让我们强壮又健康。"),
                ],
                [("healthy", "/ˈhelθi/", "adj. 健康的", "Fresh apples keep us healthy.")],
            ),
            _dictation_item(
                "pl3-d1",
                "听音逐词听写：",
                "I drink warm milk every morning.",
                "我每天早上喝温牛奶。",
            ),
        ],
    },
    {
        "id": "primary-listen-04",
        "order": 4,
        "title": "小学情景听力 Unit 4：At the City Zoo（动物朋友）",
        "subtitle": "动物特征描述与方位表达精听",
        "items": [
            _passage_item(
                "pl4-p1",
                "先盲听动物特征描述，再逐句跟读理解：",
                [
                    ("Look at the tall giraffe near the green trees.", "看绿树旁那只高高的长颈鹿。"),
                    ("It has a very long neck and eats fresh leaves.", "它有长长的脖子，吃新鲜的树叶。"),
                    ("The cute pandas are eating bamboo slowly under the sun.", "可爱的熊猫正在阳光下慢慢吃竹子。"),
                ],
                [("giraffe", "/dʒəˈrɑːf/", "n. 长颈鹿", "Look at the tall giraffe.")],
            ),
            _dictation_item(
                "pl4-d1",
                "听音逐词听写：",
                "The cute pandas are eating bamboo.",
                "可爱的熊猫正在吃竹子。",
            ),
        ],
    },
    {
        "id": "primary-listen-05",
        "order": 5,
        "title": "小学情景听力 Unit 5：Four Seasons & Weather（四季与天气）",
        "subtitle": "天气形容词与四季户外活动精听",
        "items": [
            _passage_item(
                "pl5-p1",
                "盲听四季短文，注意听每个季节的天气词：",
                [
                    ("Spring is warm and windy, so we love flying kites in the park.", "春天温暖多风，所以我们喜欢在公园放风筝。"),
                    ("Summer is hot and sunny, and children enjoy swimming in the pool.", "夏天炎热晴朗，孩子们喜欢在泳池游泳。"),
                    ("When snowy winter comes, we wear warm coats and make a snowman.", "当白雪皑皑的冬天到来时，我们穿上暖和的外套堆雪人。"),
                ],
                [("snowman", "/ˈsnəʊmæn/", "n. 雪人", "We wear warm coats and make a snowman.")],
            ),
            _dictation_item(
                "pl5-d1",
                "听音逐词听写：",
                "We love flying kites in the park.",
                "我们喜欢在公园里放风筝。",
            ),
        ],
    },
    {
        "id": "primary-listen-06",
        "order": 6,
        "title": "小学情景听力 Unit 6：Weekend Library Trip（周末出行）",
        "subtitle": "一般过去时周末活动叙事听力",
        "items": [
            _passage_item(
                "pl6-p1",
                "注意听短文中的动词过去式（went / borrowed / read）：",
                [
                    ("Last Saturday, Lily went to the city library by bus.", "上周六，莉莉乘公交车去了市图书馆。"),
                    ("She borrowed two science books and read quietly for two hours.", "她借了两本科学书，安静地读了两个小时。"),
                    ("Reading good books opens a bright window to the world.", "读好书为我们打开一扇通往世界的明亮窗户。"),
                ],
                [("borrow", "/ˈbɒrəʊ/", "v. 借入", "She borrowed two science books.")],
            ),
            _dictation_item(
                "pl6-d1",
                "听音逐词听写：",
                "Lily went to the city library by bus.",
                "莉莉乘公交车去了市图书馆。",
            ),
        ],
    },
]

EXAM_LISTENING_UNITS: list[dict[str, Any]] = [
    {
        "id": "cet4-listen-02",
        "stage": "cet4",
        "order": 2,
        "title": "CET-4 新闻精听 Unit 2：AI Tutors & Self-Directed Learning",
        "subtitle": "四级教育科技新闻 · 三阶盲听 + Earthworm 逐词听写",
        "items": [
            _passage_item(
                "c4l2-p1",
                "采用三阶精听法：第 1 遍盲听抓大意 → 第 2 遍看英文点查生词 → 第 3 遍核对双语：",
                [
                    ("A recent survey across thirty universities reveals a clear shift in study habits.", "一项覆盖三十所大学的最新调查揭示了学习习惯的明显转变。"),
                    ("Instead of waiting for weekly office hours, students increasingly use offline language tools to check grammar instantly.", "学生不再干等每周一次的答疑时间，而是越来越多地使用离线语言工具即时检查语法。"),
                    ("Educators emphasize that technology works best when paired with active recall.", "教育工作者强调，技术与主动回忆结合时效果最佳。"),
                ],
                [("emphasize", "/ˈemfəsaɪz/", "v. 强调；着重指出", "Educators emphasize that technology works best.")],
            ),
            _dictation_item(
                "c4l2-d1",
                "四级核心句逐词听写（按空格自动跳至下一词槽）：",
                "Technology works best when paired with active recall.",
                "技术与主动回忆结合时效果最佳。",
                [("recall", "/rɪˈkɔːl/", "n./v. 回忆；回想")],
            ),
        ],
    },
    {
        "id": "cet4-listen-03",
        "stage": "cet4",
        "order": 3,
        "title": "CET-4 短篇精听 Unit 3：Sleep Quality & Memory Consolidation",
        "subtitle": "四级科普短文 · 睡眠与长期记忆巩固机制",
        "items": [
            _passage_item(
                "c4l3-p1",
                "盲听抓住实验对比结论，再点击生词加入 FSRS 复习队列：",
                [
                    ("Neuroscientists have confirmed that deep sleep plays a vital role in consolidating newly learned vocabulary.", "神经科学家已证实，深度睡眠在巩固新学词汇方面起着至关重要的作用。"),
                    ("Students who slept seven hours after evening review remembered forty percent more words the next week.", "晚间复习后睡足七小时的学生，次周记住的单词量高出百分之四十。"),
                ],
                [("consolidate", "/kənˈsɒlɪdeɪt/", "v. 巩固；加强", "Deep sleep plays a vital role in consolidating vocabulary.")],
            ),
            _dictation_item(
                "c4l3-d1",
                "听音逐词听写：",
                "Deep sleep plays a vital role in consolidating memory.",
                "深度睡眠在巩固记忆方面发挥着关键作用。",
            ),
        ],
    },
    {
        "id": "cet6-listen-01",
        "stage": "cet6",
        "order": 4,
        "title": "CET-6 深度精听 Unit 4：Urban Green Spaces & Productivity",
        "subtitle": "六级社会经济讲座 · 长复合句连读与弱读捕捉",
        "items": [
            _passage_item(
                "c6l1-p1",
                "盲听捕捉复合句主干，遇到陌生产业词汇直接点击单词即时查询：",
                [
                    ("Urban planners are rethinking how pocket parks influence workplace productivity in densely populated cities.", "城市规划者正在重新思考口袋公园如何影响人口密集城市的职场生产力。"),
                    ("Brief exposure to natural greenery during lunch breaks significantly lowers stress hormones and restores cognitive focus.", "午休期间短暂接触自然绿植能显著降低压力荷尔蒙并恢复认知专注力。"),
                ],
                [("cognitive", "/ˈkɒɡnətɪv/", "adj. 认知的", "Natural greenery restores cognitive focus.")],
            ),
            _dictation_item(
                "c6l1-d1",
                "六级复合句逐词听写：",
                "Brief exposure to natural greenery restores cognitive focus.",
                "短暂接触自然绿植能恢复认知专注力。",
            ),
        ],
    },
    {
        "id": "cet6-listen-02",
        "stage": "cet6",
        "order": 5,
        "title": "CET-6 深度精听 Unit 5：Remote Work & Regional Economies",
        "subtitle": "六级商业经济访谈 · 转折信号词后的核心论点捕捉",
        "items": [
            _passage_item(
                "c6l2-p1",
                "重点听 While 转折句后半段的核心结论：",
                [
                    ("While downtown commercial landlords face rising vacancy rates, suburban neighborhoods are experiencing a revival of small cafes and shared studios.", "尽管市中心商业房东面临不断上升的空置率，但郊区社区正在经历小型咖啡馆与共享工作室的复兴。"),
                    ("Flexible schedules allow skilled professionals to balance demanding careers with family responsibilities.", "弹性日程使专业人才得以兼顾高要求职业与家庭责任。"),
                ],
                [("revival", "/rɪˈvaɪvl/", "n. 复兴；复苏", "Suburban neighborhoods are experiencing a revival.")],
            ),
            _dictation_item(
                "c6l2-d1",
                "逐词听写：",
                "Flexible schedules allow professionals to balance careers with family.",
                "弹性日程让专业人士能够平衡事业与家庭。",
            ),
        ],
    },
    {
        "id": "ielts-listen-01",
        "stage": "ielts",
        "order": 6,
        "title": "IELTS Listening Section 2： Botanical Garden Audio Tour",
        "subtitle": "雅思生活场景导览 · 方位、开放时间与设施细节定位",
        "items": [
            _passage_item(
                "il1-p1",
                "模拟雅思 Section 2 独白导览，建议先用 1.2x 倍速盲听训练抗压感：",
                [
                    ("Welcome to the Royal Botanical Conservatory, which houses over three thousand rare tropical plant species.", "欢迎来到皇家植物温室，这里收藏了三千多种珍稀热带植物。"),
                    ("Visitors are advised to start from the medicinal herb pavilion on the east wing before heading toward the glass dome.", "建议游客先从东翼的药用草本馆开始参观，随后前往玻璃穹顶。"),
                ],
                [("conservatory", "/kənˈsɜːvətri/", "n. 温室；音乐学院", "Welcome to the Royal Botanical Conservatory.")],
            ),
            _dictation_item(
                "il1-d1",
                "雅思高频考点句逐词听写：",
                "Visitors are advised to start from the east wing.",
                "建议游客从东翼开始参观。",
            ),
        ],
    },
    {
        "id": "ielts-listen-02",
        "stage": "ielts",
        "order": 7,
        "title": "IELTS Listening Section 4：Marine Bioluminescence Lecture",
        "subtitle": "雅思学术独白讲座 · 海洋生物发光机制与科研应用",
        "items": [
            _passage_item(
                "il2-p1",
                "雅思 Section 4 学术讲座盲听训练，点击任意专业词可查离线词典：",
                [
                    ("In the pitch-black depths of the ocean, bioluminescence serves not merely to attract prey, but also to camouflage vulnerable creatures against predators below.", "在漆黑的海洋深处，生物发光不仅用于吸引猎物，还能帮助脆弱生物伪装以躲避下方的捕食者。"),
                    ("Marine biologists now utilize gentle low-light cameras to observe these fragile ecosystems without disturbing natural behavior.", "海洋生物学家如今使用柔和的微光相机观察这些脆弱的生态系统，而不干扰其自然行为。"),
                ],
                [("camouflage", "/ˈkæməflɑːʒ/", "v./n. 伪装；掩护", "It helps camouflage vulnerable creatures.")],
            ),
            _dictation_item(
                "il2-d1",
                "学术核心句逐词听写：",
                "Marine biologists observe fragile ecosystems without disturbing natural behavior.",
                "海洋生物学家在不干扰自然行为的前提下观察脆弱的生态系统。",
            ),
        ],
    },
    {
        "id": "toefl-listen-01",
        "stage": "toefl",
        "order": 8,
        "title": "TOEFL Lecture：Cognitive Psychology & The Testing Effect",
        "subtitle": "托福心理学课堂讲座 · 为什么主动自测远胜于反复重读笔记",
        "items": [
            _passage_item(
                "tl1-p1",
                "托福心理学高频考点“测试效应（Testing Effect）”精听：",
                [
                    ("Many undergraduates mistakenly assume that highlighting textbooks repeatedly guarantees mastery of complex concepts.", "许多本科生误以为反复在课本上划重点就能保证掌握复杂概念。"),
                    ("Cognitive experiments consistently demonstrate that retrieving information from memory strengthens neural pathways far more effectively than passive rereading.", "认知实验一致表明，从记忆中主动提取信息比被动重读能更有效地强化神经通路。"),
                ],
                [("retrieve", "/rɪˈtriːv/", "v. 检索；提取；找回", "Retrieving information strengthens neural pathways.")],
            ),
            _dictation_item(
                "tl1-d1",
                "托福学术长句逐词听写：",
                "Retrieving information from memory strengthens neural pathways effectively.",
                "从记忆中提取信息能有效强化神经通路。",
            ),
        ],
    },
    {
        "id": "toefl-listen-02",
        "stage": "toefl",
        "order": 9,
        "title": "TOEFL Lecture：Exoplanet Atmosphere Spectroscopy",
        "subtitle": "托福天文学核心讲座 · 系外行星大气光谱分析法",
        "items": [
            _passage_item(
                "tl2-p1",
                "盲听天文学探测原理，锻炼跨学科背景听力耐力：",
                [
                    ("When a distant exoplanet passes directly in front of its host star, a tiny fraction of starlight filters through the planet's atmosphere.", "当遥远的系外行星从其母恒星正前方经过时，极小一部分星光会穿过行星大气层。"),
                    ("By analyzing which wavelengths are absorbed, astronomers can deduce the chemical composition of worlds light-years away.", "通过分析哪些波长被吸收，天文学家就能推导出数光年外星球的化学成分。"),
                ],
                [("deduce", "/dɪˈdjuːs/", "v. 推论；演绎", "Astronomers can deduce the chemical composition.")],
            ),
            _dictation_item(
                "tl2-d1",
                "逐词听写：",
                "Astronomers can deduce the chemical composition of distant worlds.",
                "天文学家可以推导出遥远星球的化学成分。",
            ),
        ],
    },
]

PRIMARY_SPEAKING_UNITS: list[dict[str, Any]] = [
    {
        "id": "primary-speak-02",
        "order": 2,
        "title": "小学口语交际 Unit 2：Polite Classroom Requests（礼貌求助与借文具）",
        "subtitle": "录音跟读 + 双轨波形节奏对比 + 离线发音核对",
        "items": [
            _shadow_item("ps2-1", "模仿语音语调，注意尾音上扬表礼貌请求：", "Excuse me, may I borrow your ruler for a moment?", "打扰一下，我可以借用一下你的尺子吗？"),
            _shadow_item("ps2-2", "自然连读跟读：", "Sure, here you are! Please remember to give it back.", "当然可以，给你！请记得还给我哦。"),
        ],
    },
    {
        "id": "primary-speak-03",
        "order": 3,
        "title": "小学口语交际 Unit 3：Ordering Food & Drinks（点餐与表达喜好）",
        "subtitle": "Would you like... 与 I'd like... 地道日常对答",
        "items": [
            _shadow_item("ps3-1", "跟读礼貌点餐句型：", "I would like a sandwich and a glass of orange juice, please.", "我想要一个三明治和一杯橙汁，谢谢。"),
            _shadow_item("ps3-2", "跟读表达喜欢的食物：", "Strawberries are my favorite fruit because they are sweet.", "草莓是我最喜欢的水果，因为它们很甜。"),
        ],
    },
    {
        "id": "primary-speak-04",
        "order": 4,
        "title": "小学口语交际 Unit 4：Asking the Way（问路与场所指路）",
        "subtitle": "turn left / go straight / next to 清晰重音表达",
        "items": [
            _shadow_item("ps4-1", "跟读礼貌问路：", "Could you tell me how to get to the science museum?", "请问你能告诉我怎么去科学博物馆吗？"),
            _shadow_item("ps4-2", "跟读清晰指路：", "Go straight ahead and turn left at the second crossing.", "一直往前走，在第二个十字路口左转。"),
        ],
    },
    {
        "id": "primary-speak-05",
        "order": 5,
        "title": "小学口语交际 Unit 5：Talking About Weather & Clothes（天气与穿搭）",
        "subtitle": "日常出门提醒与天气描述跟读",
        "items": [
            _shadow_item("ps5-1", "跟读天气与穿衣建议：", "It is raining outside today, so don't forget your umbrella.", "今天外面在下雨，别忘了带雨伞。"),
            _shadow_item("ps5-2", "跟读户外邀约：", "The weather is sunny and cool. Let's ride bikes together!", "天气晴朗凉爽，我们一起骑自行车吧！"),
        ],
    },
    {
        "id": "primary-speak-06",
        "order": 6,
        "title": "小学口语交际 Unit 6：My Weekend & Holiday Plan（周末假期计划）",
        "subtitle": "be going to 将来计划完整口语表达",
        "items": [
            _shadow_item("ps6-1", "跟读周末计划：", "I am going to visit my grandparents in the countryside this Sunday.", "这周日我打算去乡下看望爷爷奶奶。"),
            _shadow_item("ps6-2", "跟读分享阅读计划：", "We are going to practice English stories together after dinner.", "晚饭后我们打算一起练习英语故事。"),
        ],
    },
]

EXAM_SPEAKING_UNITS: list[dict[str, Any]] = [
    {
        "id": "cet4-speak-01",
        "stage": "cet4",
        "order": 3,
        "title": "四六级口语专题 Unit 3：Digital Reading vs Printed Books",
        "subtitle": "个人陈述与观点对比高分口语模板跟读",
        "items": [
            _shadow_item("c4s1-1", "跟读观点切入句（注意意群停顿与双轨波形节奏对比）：", "Personally, I prefer printed books when studying complex subjects because they minimize digital distractions.", "就我个人而言，学习复杂科目时我更喜欢纸质书，因为它们能减少电子干扰。"),
            _shadow_item("c4s1-2", "跟读折中总结句：", "Nevertheless, e-books remain indispensable for commuters who read on crowded subways.", "尽管如此，对于在拥挤地铁上阅读的通勤者而言，电子书依然不可或缺。"),
        ],
    },
    {
        "id": "cet6-speak-01",
        "stage": "cet6",
        "order": 4,
        "title": "六级口语思辨 Unit 4：Artificial Intelligence in Higher Education",
        "subtitle": "学术讨论高分句式 · 权衡效率与独立思考",
        "items": [
            _shadow_item("c6s1-1", "跟读让步转折高分句：", "While artificial intelligence accelerates literature searches, critical thinking can never be outsourced to algorithms.", "尽管人工智能加速了文献检索，但批判性思维绝不能外包给算法。"),
            _shadow_item("c6s1-2", "跟读建议措施句：", "Universities ought to guide students to use smart tools ethically and independently.", "高校应当引导学生合乎伦理且独立地使用智能工具。"),
        ],
    },
    {
        "id": "ielts-speak-03",
        "stage": "ielts",
        "order": 5,
        "title": "IELTS Speaking Part 2：A Skill You Learned Recently",
        "subtitle": "雅思口语 2 分钟个人长陈述高分地道示范句",
        "items": [
            _shadow_item("is3-1", "跟读故事背景切入句：", "One practical skill I picked up over the past year is touch-typing English vocabulary without looking at the keyboard.", "过去一年我掌握的一项实用技能是不看键盘盲打英语词汇。"),
            _shadow_item("is3-2", "跟读收获与感受句：", "At first my fingers felt clumsy, yet twenty minutes of daily practice gradually built effortless muscle memory.", "起初我的手指很笨拙，但每天二十分钟的练习逐渐建立了轻松的肌肉记忆。"),
        ],
    },
    {
        "id": "ielts-speak-04",
        "stage": "ielts",
        "order": 6,
        "title": "IELTS Speaking Part 3：Urbanization & Work-Life Balance",
        "subtitle": "雅思口语双向深度讨论 · 原因分析与社会趋势表达",
        "items": [
            _shadow_item("is4-1", "跟读原因剖析句：", "The primary reason why young professionals feel burned out is the blurred boundary between work and personal time.", "年轻职场人感到精疲力竭的主要原因是工作与个人时间界限的模糊。"),
            _shadow_item("is4-2", "跟读解决方案句：", "Expanding reliable public transit and remote work options could substantially ease daily commuting stress.", "扩展可靠的公共交通与远程办公选择能大幅缓解日常通勤压力。"),
        ],
    },
    {
        "id": "toefl-speak-01",
        "stage": "toefl",
        "order": 7,
        "title": "TOEFL Independent Speaking：Group Study vs Studying Alone",
        "subtitle": "托福独立口语 45 秒计时冲刺 · 开门见山主旨句 + 细节支撑",
        "items": [
            _shadow_item("ts1-1", "跟读 15 秒准备后的强力破题句：", "When preparing for demanding exams, I definitely prefer studying alone in a quiet room rather than joining a large group.", "在准备高难度考试时，我绝对更喜欢在安静房间里独自学习，而不是加入大团队。"),
            _shadow_item("ts1-2", "跟读具体论据支撑句：", "Studying independently allows me to focus entirely on my weakest grammar points at my own pace.", "独立学习让我能够按照自己的节奏，把全部精力集中在最薄弱的语法点上。"),
        ],
    },
    {
        "id": "toefl-speak-02",
        "stage": "toefl",
        "order": 8,
        "title": "TOEFL Integrated Speaking：Summarizing Campus Policy & Lecture",
        "subtitle": "托福综合口语 · 转述教授反驳观点与学术例证模板",
        "items": [
            _shadow_item("ts2-1", "跟读综合口语标准转述句：", "In the recording, the woman strongly opposes the university's proposal to shorten evening library hours.", "在录音中，这位女生强烈反对学校缩短晚间图书馆开放时间的提议。"),
            _shadow_item("ts2-2", "跟读教授课堂例证转述句：", "The professor illustrates this psychological phenomenon using an experiment conducted on two groups of commuters.", "教授用一项针对两组通勤者开展的实验来阐明这一心理现象。"),
        ],
    },
]


def _write_unit(packs_dir: Path, stage: str, module: str, book: str, unit: dict[str, Any]) -> None:
    """将单个课程单元写入 content/packs/<id>/lesson.json。"""
    pack_dir = packs_dir / unit["id"]
    pack_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "id": unit["id"],
        "version": "1.0.0",
        "stage": stage,
        "module": module,
        "book": book,
        "unit_order": unit["order"],
        "title": unit["title"],
        "subtitle": unit["subtitle"],
        "items": unit["items"],
    }
    (pack_dir / "lesson.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def build_all(packs_dir: Path) -> int:
    """生成全部新增小学及四六级/雅思托福听说课包。"""
    count = 0
    for u in PRIMARY_LISTENING_UNITS:
        _write_unit(packs_dir, "primary", "listening", "小学情景三阶精听 6 讲", u)
        count += 1
    for u in EXAM_LISTENING_UNITS:
        _write_unit(packs_dir, u["stage"], "listening", "四六级 / 雅思托福学术精听与听写", u)
        count += 1
    for u in PRIMARY_SPEAKING_UNITS:
        _write_unit(packs_dir, "primary", "speaking", "小学日常口语交际 6 讲", u)
        count += 1
    for u in EXAM_SPEAKING_UNITS:
        _write_unit(packs_dir, u["stage"], "speaking", "四六级 / 雅思托福高分口语跟读", u)
        count += 1
    return count


def main() -> None:
    """命令行入口。"""
    packs_dir = Path(__file__).resolve().parents[1] / "content" / "packs"
    total = build_all(packs_dir)
    print(f"Generated {total} systematic listening & speaking units.")


if __name__ == "__main__":
    main()
