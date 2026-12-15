"""小学绘本分级阅读与四六级/雅思托福阅读理解实战（带限时计时与原文证据句高亮定位）课程生成器。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _rc_item(
    item_id: str,
    prompt: str,
    time_limit_sec: int,
    sentences: list[tuple[str, str, str]],
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    """构造单篇阅读理解实战题（含句子 ID、双语译文、限时秒数及绑定证据句 ID 的多道考题）。"""
    return {
        "id": item_id,
        "type": "reading_comprehension",
        "prompt": prompt,
        "time_limit_sec": time_limit_sec,
        "tts_text": " ".join(en for _, en, _ in sentences),
        "sentences": [
            {"id": sid, "text": en, "translation": cn}
            for sid, en, cn in sentences
        ],
        "rc_questions": questions,
    }


def _q(
    qid: str,
    qtype: str,
    stem: str,
    options: list[tuple[str, str]],
    correct: str,
    evidence_id: str,
    analysis: str,
) -> dict[str, Any]:
    """构造单道阅读理解子题及原文证据句映射。"""
    return {
        "id": qid,
        "category": qtype,
        "stem": stem,
        "options": [{"id": k, "text": v} for k, v in options],
        "correct_option": correct,
        "evidence_sentence_id": evidence_id,
        "analysis": analysis,
    }


PRIMARY_READING_UNITS: list[dict[str, Any]] = [
    {
        "id": "primary-read-01",
        "order": 1,
        "title": "小学绘本阅读 Unit 1：The Little Seed's Journey（小种子的旅行）",
        "subtitle": "自然科学分级故事 · 任意词即点即查 + 细节定位训练",
        "items": [
            _rc_item(
                "pr1-1",
                "阅读小种子的成长故事（遇到不认识的词可直接点击查词），完成下方 2 道理解题：",
                180,
                [
                    ("s1", "A tiny brown seed fell into the soft garden soil in March.", "三月里，一颗小小的棕色种子落进了松软的花园泥土里。"),
                    ("s2", "Warm spring rain woke the seed up, and it drank water happily.", "温暖的春雨唤醒了小种子，它开心地喝饱了水。"),
                    ("s3", "Two weeks later, two green leaves pushed out toward the bright sun.", "两周后，两片绿叶朝着明亮的太阳钻了出来。"),
                    ("s4", "By June, it grew into a tall sunflower with a golden smile.", "到了六月，它长成了一株带着金色笑脸的高大向日葵。"),
                ],
                [
                    _q(
                        "q1", "细节定位", "What woke the tiny seed up in spring?",
                        [("A", "A snowy wind"), ("B", "Warm spring rain"), ("C", "A little bird")],
                        "B", "s2", "由第 2 句 `Warm spring rain woke the seed up` 可知唤醒种子的是温暖的春雨。",
                    ),
                    _q(
                        "q2", "推理判断", "What flower did the seed finally become in June?",
                        [("A", "A red rose"), ("B", "A white lily"), ("C", "A tall sunflower")],
                        "C", "s4", "由第 4 句 `By June, it grew into a tall sunflower` 可知它长成了高大的向日葵。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "primary-read-02",
        "order": 2,
        "title": "小学绘本阅读 Unit 2：A Rainy Day at the Science Museum",
        "subtitle": "场馆探索故事 · 时间顺序与人物行为理解",
        "items": [
            _rc_item(
                "pr2-1",
                "阅读博物馆探索短文并找出正确答案：",
                180,
                [
                    ("s1", "Last Sunday it rained heavily, so Tom cancelled his football match.", "上周日下起了大雨，所以汤姆取消了足球比赛。"),
                    ("s2", "His father drove him to the city science museum instead.", "他爸爸改为开车带他去了市科学博物馆。"),
                    ("s3", "On the second floor, a friendly robot answered Tom's questions about space.", "在二楼，一个友好的机器人回答了汤姆关于太空的问题。"),
                    ("s4", "Tom wrote in his diary that rainy days can bring wonderful surprises.", "汤姆在日记里写道：雨天也能带来奇妙的惊喜。"),
                ],
                [
                    _q(
                        "q1", "原因细节", "Why did Tom cancel his football match?",
                        [("A", "Because he was tired"), ("B", "Because it rained heavily"), ("C", "Because he lost his ball")],
                        "B", "s1", "第 1 句明确指出 `it rained heavily, so Tom cancelled his football match`。",
                    ),
                    _q(
                        "q2", "细节定位", "Where did Tom talk with the friendly robot?",
                        [("A", "On the first floor"), ("B", "In the school playground"), ("C", "On the second floor")],
                        "C", "s3", "第 3 句指出 `On the second floor, a friendly robot answered Tom's questions`。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "primary-read-03",
        "order": 3,
        "title": "小学绘本阅读 Unit 3：Grandpa's Vegetable Garden（爷爷的菜园）",
        "subtitle": "劳动与食物主题 · 数量与人物情感理解",
        "items": [
            _rc_item(
                "pr3-1",
                "阅读菜园采摘短文并回答问题：",
                180,
                [
                    ("s1", "Every autumn, Amy helps her grandpa harvest fresh vegetables.", "每年秋天，艾米都会帮爷爷采收新鲜蔬菜。"),
                    ("s2", "Red tomatoes hang like little lanterns on green vines.", "红彤彤的番茄像小灯笼一样挂在绿藤上。"),
                    ("s3", "Amy pulled three orange carrots out of the earth for their pet rabbit.", "艾米从土里拔出三根橙色的胡萝卜喂他们的宠物兔。"),
                    ("s4", "Sharing food grown by their own hands makes dinner taste sweeter.", "分享亲手种植的食物让晚餐尝起来格外香甜。"),
                ],
                [
                    _q(
                        "q1", "修辞理解", "What do the red tomatoes look like in the story?",
                        [("A", "Little lanterns"), ("B", "Yellow stars"), ("C", "White clouds")],
                        "A", "s2", "第 2 句使用比喻 `Red tomatoes hang like little lanterns`（像小灯笼）。",
                    ),
                    _q(
                        "q2", "细节定位", "Who were the three orange carrots for?",
                        [("A", "Her teacher"), ("B", "Their pet rabbit"), ("C", "A neighbor")],
                        "B", "s3", "第 3 句指出拔出三根胡萝卜是为了 `for their pet rabbit`。",
                    ),
                ],
            )
        ],
    },
]

EXAM_READING_UNITS: list[dict[str, Any]] = [
    {
        "id": "cet4-read-01",
        "stage": "cet4",
        "order": 1,
        "title": "CET-4 仔细阅读 Unit 1：Attention Fragmentation in the Smartphone Era",
        "subtitle": "四级真题级议论文 · 限时 8 分钟 · 同义替换与出题证据句定位",
        "items": [
            _rc_item(
                "c4r1-1",
                "建议开启右上角倒计时（8 分钟），先通读定位再作答；提交后原文将自动高亮每题的出题证据句：",
                480,
                [
                    ("s1", "Most college students believe they can check instant messages during a lecture without missing crucial concepts.", "大多数大学生认为自己可以在听课期间查看即时消息而不漏掉关键概念。"),
                    ("s2", "Yet cognitive psychologists warn that the human brain does not truly multitask; instead, it switches rapidly between competing targets.", "然而认知心理学家警告说，人类大脑并非真正的多任务并行，而是在竞争目标之间快速切换。"),
                    ("s3", "Each switch carries a hidden mental tax, requiring up to twenty seconds to regain full analytical depth.", "每次切换都会带来隐性的脑力损耗，往往需要长达二十秒才能重新进入深度分析状态。"),
                    ("s4", "In a controlled campus experiment, participants who left their phones in another room scored significantly higher on reasoning tests—even compared with peers whose phones were silent on the desk.", "在一项受控校园实验中，把手机放在另一个房间的受试者在推理测试中得分显著更高——甚至高于手机静音放在桌上的同伴。"),
                    ("s5", "Researchers conclude that the mere visible presence of a smartphone drains working memory reserved for problem solving.", "研究人员得出结论：仅仅是智能手机出现在视线范围内，就会消耗本应用于解决问题的工作记忆。"),
                ],
                [
                    _q(
                        "q1", "细节同义替换", "According to cognitive psychologists, what actually happens when students try to multitask?",
                        [
                            ("A", "Their brains process two streams of audio simultaneously."),
                            ("B", "Their brains shift back and forth quickly between tasks."),
                            ("C", "Their long-term memory capacity expands under pressure."),
                            ("D", "They immediately filter out irrelevant notifications."),
                        ],
                        "B", "s2", "原文第 2 句 `switches rapidly between competing targets` 同义替换为选项 B 中的 `shift back and forth quickly between tasks`。",
                    ),
                    _q(
                        "q2", "实验结论题", "What did the campus experiment reveal about a silent phone placed on the desk?",
                        [
                            ("A", "It had exactly the same benefit as leaving the phone in another room."),
                            ("B", "It improved participants' speed on simple arithmetic tasks."),
                            ("C", "It still reduced reasoning performance compared with removing it from sight."),
                            ("D", "It bothered teachers far more than the students themselves."),
                        ],
                        "C", "s4", "第 4–5 句对比表明：即使手机静音放桌上，推理表现仍不如把手机放到另一间看不见的屋子。",
                    ),
                    _q(
                        "q3", "主旨归纳题", "What is the main takeaway of the passage?",
                        [
                            ("A", "Physical separation from smartphones protects deep cognitive focus."),
                            ("B", "Universities should ban all laptops from lecture halls."),
                            ("C", "Instant messaging apps help students collaborate during lectures."),
                            ("D", "Twenty seconds of rest is enough to cure mental fatigue."),
                        ],
                        "A", "s5", "全文围绕注意力切换损耗与实验结论（第 5 句）展开：将手机移出视线能保护深度认知与工作记忆。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "cet6-read-01",
        "stage": "cet6",
        "order": 2,
        "title": "CET-6 深度阅读 Unit 2：The Paradox of Efficiency in Urban Logistics",
        "subtitle": "六级经济与环境评述 · 转折逻辑与作者态度推断",
        "items": [
            _rc_item(
                "c6r1-1",
                "六级仔细阅读实战（限时 8 分钟），注意抓取 However / Paradoxically 后的核心转折：",
                480,
                [
                    ("s1", "Same-day delivery has evolved from a luxury perk into a baseline expectation among urban consumers.", "当日达已从一种奢侈福利演变为城市消费者的基本预期。"),
                    ("s2", "To meet tight deadlines, delivery vans frequently depart half-empty rather than waiting to consolidate neighborhood orders.", "为了赶上紧迫的时限，配送货车往往半空着就出发，而不是等待合并同一社区的订单。"),
                    ("s3", "Paradoxically, algorithms designed to optimize individual speed have multiplied curb congestion and tailpipe emissions across metropolitan centers.", "吊诡的是，旨在优化单次配送速度的算法，反而成倍增加了大都市中心的路边拥堵与尾气排放。"),
                    ("s4", "Several European municipalities have responded by establishing shared micro-hubs on city outskirts, where parcels transfer onto electric cargo bikes for the final mile.", "欧洲多个市政当局对此作出回应，在城市边缘建立共享微型集散站，包裹在那里转装上电动货运自行车完成最后一公里配送。"),
                    ("s5", "Preliminary audits indicate that nudging shoppers to accept a forty-eight-hour window cuts per-package carbon output by nearly a third.", "初步审计表明，引导消费者接受 48 小时配送窗口可将单件包裹碳排放削减近三分之一。"),
                ],
                [
                    _q(
                        "q1", "因果细节题", "Why do delivery vans often leave warehouses half-empty?",
                        [
                            ("A", "Fuel prices have dropped sharply in metropolitan centers."),
                            ("B", "Consumers are ordering fewer household goods online."),
                            ("C", "Strict same-day deadlines prevent batching nearby orders."),
                            ("D", "Municipal laws restrict the weight of commercial vehicles."),
                        ],
                        "C", "s2", "第 2 句明确指出 `To meet tight deadlines, delivery vans frequently depart half-empty rather than waiting to consolidate neighborhood orders`。",
                    ),
                    _q(
                        "q2", "词汇与句意推断", "What is the 'paradox' highlighted by the author in Sentence 3?",
                        [
                            ("A", "Faster single-order algorithms worsen overall city traffic and pollution."),
                            ("B", "Electric cargo bikes move faster than conventional vans on highways."),
                            ("C", "Shoppers pay higher fees for slower forty-eight-hour shipping."),
                            ("D", "Suburban warehouses cost more to rent than downtown stores."),
                        ],
                        "A", "s3", "第 3 句 `Paradoxically...` 指出：优化个体速度的算法反而加剧了整体城市拥堵与排放。",
                    ),
                    _q(
                        "q3", "措施效果题", "How can per-package carbon emissions be reduced by nearly one-third?",
                        [
                            ("A", "By closing all suburban micro-hubs during weekends."),
                            ("B", "By encouraging buyers to choose a two-day delivery timeframe."),
                            ("C", "By replacing human couriers entirely with aerial drones."),
                            ("D", "By taxing online retailers based on warehouse floor area."),
                        ],
                        "B", "s5", "第 5 句 `accept a forty-eight-hour window` 即同义对应选项 B 的 `a two-day delivery timeframe`。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "ielts-read-01",
        "stage": "ielts",
        "order": 3,
        "title": "IELTS Academic Reading：Rewilding Peatlands & Carbon Sequestration",
        "subtitle": "雅思学术阅读 Passage 2 难度 · 生态修复机制与科研观点核对",
        "items": [
            _rc_item(
                "ir1-1",
                "雅思学术阅读定位训练（限时 9 分钟），点击任意生词可即时查看 77 万词 ECDICT 柯林斯星级释义：",
                540,
                [
                    ("s1", "Although tropical rainforests dominate public discussions of climate mitigation, northern peatlands store twice as much carbon as all the world's forests combined.", "尽管热带雨林在气候缓解的公共讨论中占据主导地位，但北方泥炭地储存的碳量是全球所有森林总和的两倍。"),
                    ("s2", "For centuries, landowners drained these waterlogged bogs through deep trenches to create pasture and harvest peat for fuel.", "几个世纪以来，土地所有者通过深沟排干这些积水沼泽，以开辟牧场并开采泥炭作为燃料。"),
                    ("s3", "Once exposed to oxygen, however, dried peat decomposes rapidly, transforming an ancient carbon sink into a persistent source of greenhouse gases.", "然而一旦暴露在氧气中，干涸的泥炭会迅速分解，使古老的碳汇逆转为持续释放温室气体的排放源。"),
                    ("s4", "Ecologists in Scotland are now blocking drainage ditches with timber dams to raise water tables and reintroduce sphagnum moss.", "苏格兰生态学家如今正用木坝封堵排水沟，以抬升地下水位并重新引入泥炭藓。"),
                    ("s5", "While full ecological recovery spans decades, re-wetting halts carbon leakage almost immediately and buffers downstream villages against flash floods.", "尽管完整的生态恢复需要数十年，但重新蓄水几乎能立即止住碳泄漏，并为下游村庄缓冲山洪风险。"),
                ],
                [
                    _q(
                        "q1", "数据对比题", "How do northern peatlands compare with global forests in terms of carbon storage?",
                        [
                            ("A", "They hold roughly half the carbon of tropical rainforests."),
                            ("B", "They contain double the carbon stored in all forests worldwide."),
                            ("C", "They absorb carbon only during warm summer months."),
                            ("D", "They lost all stored carbon prior to the industrial era."),
                        ],
                        "B", "s1", "第 1 句 `store twice as much carbon as all the world's forests combined` 对应 B `double the carbon`。",
                    ),
                    _q(
                        "q2", "机制原理题", "What triggers drained peatlands to release greenhouse gases?",
                        [
                            ("A", "Contact with oxygen causes dried peat to break down rapidly."),
                            ("B", "Excessive growth of sphagnum moss consumes soil nutrients."),
                            ("C", "Timber dams trap warm water during winter storms."),
                            ("D", "Downstream flash floods wash mineral layers away."),
                        ],
                        "A", "s3", "第 3 句 `Once exposed to oxygen, however, dried peat decomposes rapidly...` 明确说明接触氧气导致干泥炭分解排碳。",
                    ),
                    _q(
                        "q3", "双重效益题", "Besides stopping carbon leakage, what immediate benefit does re-wetting provide?",
                        [
                            ("A", "It produces cheap timber for nearby highland farms."),
                            ("B", "It completes full biodiversity restoration within one year."),
                            ("C", "It reduces sudden flooding risks for communities downstream."),
                            ("D", "It expands dry grazing pasture for livestock."),
                        ],
                        "C", "s5", "第 5 句 `buffers downstream villages against flash floods` 同义替换选项 C。",
                    ),
                ],
            )
        ],
    },
    {
        "id": "toefl-read-01",
        "stage": "toefl",
        "order": 4,
        "title": "TOEFL Academic Reading：Venetian Glassmaking & Guild Secrecy",
        "subtitle": "托福历史人文高频篇章 · 因果推理与政策动机分析",
        "items": [
            _rc_item(
                "tr1-1",
                "托福学术阅读实战（限时 9 分钟），重点把握历史因果链与表面理由背后的真实动机：",
                540,
                [
                    ("s1", "In 1291, the Venetian Republic ordered all glassmakers to relocate their furnaces from central Venice to the nearby island of Murano.", "1291 年，威尼斯共和国下令所有玻璃工匠将熔炉从威尼斯市中心迁往附近的穆拉诺岛。"),
                    ("s2", "Officially, authorities justified the decree as a fire-prevention measure to protect the city's crowded wooden warehouses.", "官方层面上，当局将该法令解释为保护城市密集木质仓库的防火措施。"),
                    ("s3", "Historians note, however, that isolating artisans on a guarded island also enabled Venice to monopolize lucrative formulas for crystal-clear glass.", "然而历史学家指出，将工匠隔离在受守卫的岛屿上，也使威尼斯得以垄断利润丰厚的透明水晶玻璃配方。"),
                    ("s4", "Master craftsmen enjoyed aristocratic privileges—their daughters could wed noblemen—yet leaving the republic without permission carried severe penalties.", "工艺大师享有贵族般的特权——他们的女儿可以嫁给贵族——但未经许可离开共和国将面临严厉惩罚。"),
                    ("s5", "Despite these strict controls, rival European courts eventually lured discontented apprentices abroad, diffusing Venetian techniques across seventeenth-century Europe.", "尽管控制严密，竞争对手的欧洲宫廷最终还是诱使不满的学徒外流，在十七世纪将威尼斯工艺扩散至整个欧洲。"),
                ],
                [
                    _q(
                        "q1", "动机辨析题", "Beyond fire safety, why did Venetian rulers concentrate glassmakers on Murano?",
                        [
                            ("A", "Murano possessed abundant natural deposits of pure quartz sand."),
                            ("B", "Seclusion helped safeguard profitable glassmaking trade secrets."),
                            ("C", "Artisans demanded lower taxes on outlying islands."),
                            ("D", "Foreign merchants were forbidden from entering central Venice."),
                        ],
                        "B", "s3", "第 3 句指出真实深层动机是 `monopolize lucrative formulas for crystal-clear glass`（垄断高利润配方机密）。",
                    ),
                    _q(
                        "q2", "细节对比题", "How did the Venetian state treat master glassmakers?",
                        [
                            ("A", "It granted high social status while restricting their freedom to emigrate."),
                            ("B", "It forced them to rotate jobs every two years with shipbuilders."),
                            ("C", "It encouraged them to open branch workshops in Paris and London."),
                            ("D", "It barred their families from marrying into noble households."),
                        ],
                        "A", "s4", "第 4 句 `enjoyed aristocratic privileges ... yet leaving the republic without permission carried severe penalties` 体现恩威并施。",
                    ),
                    _q(
                        "q3", "历史结果题", "How did Venetian glassmaking knowledge ultimately spread across Europe?",
                        [
                            ("A", "Venice auctioned its official recipe books during a fiscal crisis."),
                            ("B", "Foreign rulers persuaded dissatisfied apprentices to relocate."),
                            ("C", "Printed encyclopedias revealed furnace blueprints in 1300."),
                            ("D", "A major fire destroyed Murano and scattered all guild elders."),
                        ],
                        "B", "s5", "第 5 句 `rival European courts eventually lured discontented apprentices abroad` 对应选项 B。",
                    ),
                ],
            )
        ],
    },
]


def build_all(packs_dir: Path) -> int:
    """生成全部小学绘本阅读与四六级/雅思托福阅读理解实战课包。"""
    count = 0
    for u in PRIMARY_READING_UNITS:
        pack_dir = packs_dir / u["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": u["id"],
            "version": "1.0.0",
            "stage": "primary",
            "module": "reading",
            "book": "小学分级绘本阅读理解",
            "unit_order": u["order"],
            "title": u["title"],
            "subtitle": u["subtitle"],
            "items": u["items"],
        }
        (pack_dir / "lesson.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        count += 1

    for u in EXAM_READING_UNITS:
        pack_dir = packs_dir / u["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "id": u["id"],
            "version": "1.0.0",
            "stage": u["stage"],
            "module": "reading",
            "book": "四六级 / 雅思托福限时阅读理解实战",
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
    """命令行入口。"""
    packs_dir = Path(__file__).resolve().parents[1] / "content" / "packs"
    total = build_all(packs_dir)
    print(f"Generated {total} reading comprehension units.")


if __name__ == "__main__":
    main()
