"""完整 48 个国际音标（IPA）与小学 16 大类自然拼读（Phonics）课包生成器。

生成的全部单元采用标准 phonetics_card 题型，音频默认通过服务端 /api/tts/speak
按需合成并永久缓存至 data/audio_cache/，首次点击秒出美音，二次起断网可用。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _make_phonics_item(
    item_id: str,
    symbol: str,
    rule_title: str,
    mouth_tip: str,
    segments: list[str],
    highlight_index: int,
    examples: list[tuple[str, str, str]],
    tts_sentence: str,
) -> dict[str, Any]:
    """构造单条音标/自然拼读学习卡片。"""
    return {
        "id": item_id,
        "type": "phonics_card",
        "prompt": f"掌握 {symbol}（{rule_title}）：先听示范发音，再录音跟读对比",
        "symbol": symbol,
        "rule_title": rule_title,
        "mouth_tip": mouth_tip,
        "segments": segments,
        "highlight_index": highlight_index,
        "examples": [
            {"word": w, "phonetic": ipa, "meaning": cn} for w, ipa, cn in examples
        ],
        "tts_text": tts_sentence,
        "vocab": [
            {
                "word": examples[0][0],
                "phonetic": examples[0][1],
                "meaning": examples[0][2],
                "source_sentence": tts_sentence,
            }
        ],
    }


IPA_UNITS: list[dict[str, Any]] = [
    {
        "id": "ipa-full-01",
        "order": 3,
        "title": "48 国际音标 Unit 1：前元音与中元音（6 个）",
        "subtitle": "/iː/ /ɪ/ /e/ /æ/ /ɜː/ /ə/ · 口型与舌位精讲",
        "items": [
            ("/iː/", "长元音 /iː/", "嘴角向两侧拉紧微笑，舌尖抵下齿，发音长而紧。", ["sh", "ee", "p"], 1, [("sheep", "/ʃiːp/", "绵羊"), ("meet", "/miːt/", "遇见"), ("seat", "/siːt/", "座位")], "sheep, meet, seat. Please take a seat."),
            ("/ɪ/", "短元音 /ɪ/", "嘴唇放松微开，舌位略低于 /iː/，短促轻快。", ["sh", "i", "p"], 1, [("ship", "/ʃɪp/", "轮船"), ("sit", "/sɪt/", "坐"), ("live", "/lɪv/", "居住")], "ship, sit, live. We live near the big ship."),
            ("/e/", "短元音 /e/", "唇形自然微扁，上下齿间约容一指，短促发音。", ["b", "e", "d"], 1, [("bed", "/bed/", "床"), ("desk", "/desk/", "书桌"), ("head", "/hed/", "头")], "bed, desk, head. The red pen is on the desk."),
            ("/æ/", "短元音 /æ/", "嘴角尽量向两侧拉开，下巴压低，开口最大。", ["b", "a", "g"], 1, [("bag", "/bæɡ/", "包"), ("map", "/mæp/", "地图"), ("plan", "/plæn/", "计划")], "bag, map, plan. Pack the map in your bag."),
            ("/ɜː/", "长元音 /ɜː/", "舌身平放中央微微卷起，嘴唇自然微张拉长。", ["b", "ir", "d"], 1, [("bird", "/bɜːd/", "鸟"), ("work", "/wɜːk/", "工作"), ("learn", "/lɜːn/", "学习")], "bird, work, learn. Early birds learn fast."),
            ("/ə/", "中元音 /ə/（央元音）", "英语最高频弱读音，口腔完全放松轻轻吐出。", ["a", "bout"], 0, [("about", "/əˈbaʊt/", "关于"), ("teacher", "/ˈtiːtʃə/", "老师"), ("sofa", "/ˈsəʊfə/", "沙发")], "about, teacher, sofa. Tell me about your teacher."),
        ],
    },
    {
        "id": "ipa-full-02",
        "order": 4,
        "title": "48 国际音标 Unit 2：后元音（6 个）",
        "subtitle": "/ɑː/ /ʌ/ /ɔː/ /ɒ/ /uː/ /ʊ/ · 口腔后部共鸣",
        "items": [
            ("/ɑː/", "长元音 /ɑː/", "口张大，舌身压低后缩，拉长发浑厚的“啊”。", ["c", "ar"], 1, [("car", "/kɑː/", "汽车"), ("park", "/pɑːk/", "公园"), ("start", "/stɑːt/", "开始")], "car, park, start. Park the car and start."),
            ("/ʌ/", "短元音 /ʌ/", "口半开放松，舌中部稍抬，短促发轻“阿”。", ["c", "u", "p"], 1, [("cup", "/kʌp/", "杯子"), ("bus", "/bʌs/", "公交车"), ("luck", "/lʌk/", "运气")], "cup, bus, luck. Good luck on the bus."),
            ("/ɔː/", "长元音 /ɔː/", "双唇收圆向前突出，舌后部抬起拉长。", ["d", "oor"], 1, [("door", "/dɔː/", "门"), ("more", "/mɔː/", "更多"), ("talk", "/tɔːk/", "交谈")], "door, more, talk. Open the door and talk more."),
            ("/ɒ/", "短元音 /ɒ/", "口张大双唇略圆，舌后部低平，短促有力。", ["h", "o", "t"], 1, [("hot", "/hɒt/", "热的"), ("box", "/bɒks/", "盒子"), ("stop", "/stɒp/", "停止")], "hot, box, stop. Stop by the coffee shop."),
            ("/uː/", "长元音 /uː/", "双唇收小成圆形并前突，发音饱满拉长。", ["f", "oo", "d"], 1, [("food", "/fuːd/", "食物"), ("blue", "/bluː/", "蓝色"), ("room", "/ruːm/", "房间")], "food, blue, room. Good food in the blue room."),
            ("/ʊ/", "短元音 /ʊ/", "双唇微圆放松，比 /uː/ 开口略大且短促。", ["b", "oo", "k"], 1, [("book", "/bʊk/", "书"), ("look", "/lʊk/", "看"), ("good", "/ɡʊd/", "好的")], "book, look, good. Look at this good book."),
        ],
    },
    {
        "id": "ipa-full-03",
        "order": 5,
        "title": "48 国际音标 Unit 3：全部双元音（8 个）",
        "subtitle": "/eɪ/ /aɪ/ /ɔɪ/ /aʊ/ /əʊ/ /ɪə/ /eə/ /ʊə/ · 平滑滑动",
        "items": [
            ("/eɪ/", "合口双元音 /eɪ/", "由 /e/ 平滑滑向 /ɪ/，前重后轻。", ["d", "ay"], 1, [("day", "/deɪ/", "一天"), ("make", "/meɪk/", "制作"), ("train", "/treɪn/", "火车")], "day, make, train. Make a plan today."),
            ("/aɪ/", "合口双元音 /aɪ/", "由 /a/ 平滑滑向 /ɪ/，口型从大变小。", ["t", "i", "me"], 1, [("time", "/taɪm/", "时间"), ("light", "/laɪt/", "光"), ("try", "/traɪ/", "尝试")], "time, light, try. Try one more time."),
            ("/ɔɪ/", "合口双元音 /ɔɪ/", "由圆唇 /ɔ/ 滑向扁唇 /ɪ/。", ["b", "oy"], 1, [("boy", "/bɔɪ/", "男孩"), ("voice", "/vɔɪs/", "声音"), ("choice", "/tʃɔɪs/", "选择")], "boy, voice, choice. A wise choice with a clear voice."),
            ("/aʊ/", "合口双元音 /aʊ/", "由大口 /a/ 滑向圆唇 /ʊ/。", ["h", "ou", "se"], 1, [("house", "/haʊs/", "房子"), ("sound", "/saʊnd/", "声音"), ("now", "/naʊ/", "现在")], "house, sound, now. Listen to the sound now."),
            ("/əʊ/", "合口双元音 /əʊ/", "由放松 /ə/ 滑向收圆 /ʊ/，注意收圆唇。", ["g", "o"], 1, [("go", "/ɡəʊ/", "去"), ("home", "/həʊm/", "家"), ("focus", "/ˈfəʊkəs/", "专注")], "go, home, focus. Go home and focus."),
            ("/ɪə/", "集中双元音 /ɪə/", "由 /ɪ/ 平滑滑向央元音 /ə/。", ["h", "ere"], 1, [("here", "/hɪə/", "这里"), ("clear", "/klɪə/", "清晰的"), ("idea", "/aɪˈdɪə/", "想法")], "here, clear, idea. Here is a clear idea."),
            ("/eə/", "集中双元音 /eə/", "由 /e/ 平滑滑向央元音 /ə/。", ["c", "are"], 1, [("care", "/keə/", "关心"), ("share", "/ʃeə/", "分享"), ("pair", "/peə/", "一对")], "care, share, pair. Share your notes with care."),
            ("/ʊə/", "集中双元音 /ʊə/", "由 /ʊ/ 平滑滑向央元音 /ə/。", ["t", "our"], 1, [("tour", "/tʊə/", "旅行"), ("sure", "/ʃʊə/", "确信的"), ("pure", "/pjʊə/", "纯粹的")], "tour, sure, pure. I am sure you will enjoy the tour."),
        ],
    },
    {
        "id": "ipa-full-04",
        "order": 6,
        "title": "48 国际音标 Unit 4：爆破音（6 个）",
        "subtitle": "/p/ /b/ /t/ /d/ /k/ /ɡ/ · 清浊成对与送气控制",
        "items": [
            ("/p/", "清爆破音 /p/", "双唇紧闭后突然张开送气，声带不振动。", ["p", "en"], 0, [("pen", "/pen/", "钢笔"), ("paper", "/ˈpeɪpə/", "纸"), ("top", "/tɒp/", "顶部")], "pen, paper, top. Put the pen on top of the paper."),
            ("/b/", "浊爆破音 /b/", "口型同 /p/，但声带明显振动、送气较弱。", ["b", "ook"], 0, [("book", "/bʊk/", "书"), ("best", "/best/", "最好的"), ("club", "/klʌb/", "社团")], "book, best, club. The best book club."),
            ("/t/", "清爆破音 /t/", "舌尖抵上齿龈后弹开送气，声带不振。", ["t", "ime"], 0, [("time", "/taɪm/", "时间"), ("test", "/test/", "测验"), ("note", "/nəʊt/", "笔记")], "time, test, note. Take a note before the test."),
            ("/d/", "浊爆破音 /d/", "口型同 /t/，声带振动，避免拖带多余元音。", ["d", "ay"], 0, [("day", "/deɪ/", "天"), ("deep", "/diːp/", "深的"), ("read", "/riːd/", "阅读")], "day, deep, read. Deep reading every day."),
            ("/k/", "清爆破音 /k/", "舌后部抵软腭后爆破送气，声带不振。", ["k", "ey"], 0, [("key", "/kiː/", "钥匙；关键"), ("class", "/klɑːs/", "课堂"), ("check", "/tʃek/", "核对")], "key, class, check. Check the key points in class."),
            ("/ɡ/", "浊爆破音 /ɡ/", "口型同 /k/，声带振动发出浑厚 /ɡ/。", ["g", "oal"], 0, [("goal", "/ɡəʊl/", "目标"), ("grade", "/ɡreɪd/", "成绩"), ("big", "/bɪɡ/", "大的")], "goal, grade, big. Set a clear goal for a better grade."),
        ],
    },
    {
        "id": "ipa-full-05",
        "order": 7,
        "title": "48 国际音标 Unit 5：摩擦音（一）（6 个）",
        "subtitle": "/f/ /v/ /θ/ /ð/ /s/ /z/ · 唇齿与咬舌发音",
        "items": [
            ("/f/", "清摩擦音 /f/", "上齿轻咬下唇送气摩擦，声带不振。", ["f", "act"], 0, [("fact", "/fækt/", "事实"), ("focus", "/ˈfəʊkəs/", "专注"), ("leaf", "/liːf/", "叶子")], "fact, focus, leaf. Focus on the key facts."),
            ("/v/", "浊摩擦音 /v/", "上齿轻咬下唇并振动声带，切勿读成 /w/。", ["v", "oice"], 0, [("voice", "/vɔɪs/", "声音"), ("very", "/ˈveri/", "非常"), ("review", "/rɪˈvjuː/", "复习")], "voice, very, review. Review your voice recording."),
            ("/θ/", "清咬舌音 /θ/", "舌尖轻夹上下门牙间送气，声带不振。", ["th", "ink"], 0, [("think", "/θɪŋk/", "思考"), ("thank", "/θæŋk/", "感谢"), ("method", "/ˈmeθəd/", "方法")], "think, thank, method. Think through every method."),
            ("/ð/", "浊咬舌音 /ð/", "舌尖轻夹上下门牙间送气并振动声带。", ["th", "is"], 0, [("this", "/ðɪs/", "这个"), ("that", "/ðæt/", "那个"), ("smooth", "/smuːð/", "流畅的")], "this, that, smooth. This rhythm sounds smooth."),
            ("/s/", "清摩擦音 /s/", "舌端近上齿龈，气流从窄缝挤出，声带不振。", ["s", "kill"], 0, [("skill", "/skɪl/", "技能"), ("study", "/ˈstʌdi/", "学习"), ("pass", "/pɑːs/", "通过")], "skill, study, pass. Study smart to pass."),
            ("/z/", "浊摩擦音 /z/", "口型同 /s/，声带明显振动如蜜蜂嗡鸣。", ["z", "one"], 0, [("zone", "/zəʊn/", "区域"), ("zero", "/ˈzɪərəʊ/", "零"), ("quiz", "/kwɪz/", "测验")], "zone, zero, quiz. A quiet study zone for every quiz."),
        ],
    },
    {
        "id": "ipa-full-06",
        "order": 8,
        "title": "48 国际音标 Unit 6：摩擦音（二）与破擦音（5 个）",
        "subtitle": "/ʃ/ /ʒ/ /h/ /tʃ/ /dʒ/ · 卷舌与气流控制",
        "items": [
            ("/ʃ/", "清摩擦音 /ʃ/", "双唇微翘前突，舌身略后抬送气。", ["sh", "are"], 0, [("share", "/ʃeə/", "分享"), ("short", "/ʃɔːt/", "短的"), ("finish", "/ˈfɪnɪʃ/", "完成")], "share, short, finish. Finish a short session."),
            ("/ʒ/", "浊摩擦音 /ʒ/", "口型同 /ʃ/，声带振动，常见于 -sion/-sure。", ["vi", "s", "ion"], 1, [("vision", "/ˈvɪʒn/", "视野"), ("measure", "/ˈmeʒə/", "衡量"), ("usual", "/ˈjuːʒuəl/", "通常的")], "vision, measure, usual. Measure your progress as usual."),
            ("/h/", "清声门摩擦音 /h/", "口腔放松，气流直接从喉咙轻轻呼出。", ["h", "abit"], 0, [("habit", "/ˈhæbɪt/", "习惯"), ("help", "/help/", "帮助"), ("hope", "/həʊp/", "希望")], "habit, help, hope. Good habits help you grow."),
            ("/tʃ/", "清破擦音 /tʃ/", "双唇略突，舌端先堵后擦，清脆有力。", ["ch", "eck"], 0, [("check", "/tʃek/", "检查"), ("chart", "/tʃɑːt/", "图表"), ("speech", "/spiːtʃ/", "演讲")], "check, chart, speech. Check the chart before your speech."),
            ("/dʒ/", "浊破擦音 /dʒ/", "口型同 /tʃ/，声带振动。", ["j", "ob"], 0, [("job", "/dʒɒb/", "工作"), ("page", "/peɪdʒ/", "页"), ("knowledge", "/ˈnɒlɪdʒ/", "知识")], "job, page, knowledge. Turn the page to build knowledge."),
        ],
    },
    {
        "id": "ipa-full-07",
        "order": 9,
        "title": "48 国际音标 Unit 7：复合破擦音与鼻音（7 个）",
        "subtitle": "/tr/ /dr/ /ts/ /dz/ /m/ /n/ /ŋ/ · 鼻腔共鸣",
        "items": [
            ("/tr/", "清破擦音 /tr/", "双唇微突，舌尖卷向硬腭同时送气。", ["tr", "ain"], 0, [("train", "/treɪn/", "训练；火车"), ("trend", "/trend/", "趋势"), ("try", "/traɪ/", "尝试")], "train, trend, try. Train daily and follow the trend."),
            ("/dr/", "浊破擦音 /dr/", "口型同 /tr/，声带振动。", ["dr", "ill"], 0, [("drill", "/drɪl/", "操练"), ("dream", "/driːm/", "梦想"), ("drive", "/draɪv/", "驱动")], "drill, dream, drive. Daily drills drive your dream."),
            ("/ts/", "清破擦音 /ts/", "舌尖抵齿龈后滑向 /s/，常见于复数词尾。", ["ca", "ts"], 1, [("cats", "/kæts/", "猫(复数)"), ("habits", "/ˈhæbɪts/", "习惯(复数)"), ("points", "/pɔɪnts/", "要点")], "cats, habits, points. Review the key points."),
            ("/dz/", "浊破擦音 /dz/", "舌尖抵齿龈后滑向 /z/，声带振动。", ["wor", "ds"], 1, [("words", "/wɜːdz/", "单词"), ("cards", "/kɑːdz/", "卡片"), ("friends", "/frendz/", "朋友")], "words, cards, friends. Practice new words with cards."),
            ("/m/", "双唇鼻音 /m/", "双唇紧闭，气流完全从鼻腔送出并振动声带。", ["m", "ap"], 0, [("map", "/mæp/", "地图"), ("memory", "/ˈmeməri/", "记忆"), ("time", "/taɪm/", "时间")], "map, memory, time. Memory grows over time."),
            ("/n/", "齿龈鼻音 /n/", "舌尖抵住上齿龈，嘴微张，气流从鼻腔出。", ["n", "ote"], 0, [("note", "/nəʊt/", "笔记"), ("name", "/neɪm/", "名字"), ("plan", "/plæn/", "计划")], "note, name, plan. Write your plan in a note."),
            ("/ŋ/", "软腭后鼻音 /ŋ/", "舌后部抵软腭，发 -ng 尾音，绝不发成 /n/。", ["so", "ng"], 1, [("song", "/sɒŋ/", "歌曲"), ("long", "/lɒŋ/", "长的"), ("speaking", "/ˈspiːkɪŋ/", "口语")], "song, long, speaking. Speaking fluently takes long practice."),
        ],
    },
    {
        "id": "ipa-full-08",
        "order": 10,
        "title": "48 国际音标 Unit 8：舌侧音与半元音（4 个）",
        "subtitle": "/l/ /r/ /j/ /w/ · 清晰 L 与模糊 L 辨析",
        "items": [
            ("/l/", "舌侧音 /l/", "元音前发清晰 /l/（light）；词尾发模糊 /l/，舌尖务必顶上齿龈（school）。", ["l", "ight"], 0, [("light", "/laɪt/", "光"), ("level", "/ˈlevl/", "水平"), ("school", "/skuːl/", "学校")], "light, level, school. Level up your English at school."),
            ("/r/", "卷舌音 /r/", "舌尖向上齿龈后部微微卷起，但不接触上腭，双唇略圆。", ["r", "ead"], 0, [("read", "/riːd/", "阅读"), ("right", "/raɪt/", "正确的"), ("grammar", "/ˈɡræmə/", "语法")], "read, right, grammar. Read right through the grammar."),
            ("/j/", "半元音 /j/", "舌前部向硬腭抬起，快速滑向后面元音。", ["y", "es"], 0, [("yes", "/jes/", "是的"), ("year", "/jɪə/", "年"), ("use", "/juːz/", "使用")], "yes, year, use. Use English every day this year."),
            ("/w/", "半元音 /w/", "双唇收圆前突如吹哨，快速滑向后元音，注意与 /v/ 区分。", ["w", "ord"], 0, [("word", "/wɜːd/", "单词"), ("week", "/wiːk/", "周"), ("well", "/wel/", "好地")], "word, week, well. Learn every word well this week."),
        ],
    },
]

PHONICS_UNITS: list[dict[str, Any]] = [
    {
        "id": "phonics-full-03",
        "order": 3,
        "title": "自然拼读 Unit 3：短元音 i / o / u 全掌握",
        "subtitle": "补齐 5 大短元音闭音节 · 听音拼词",
        "items": [
            ("i → /ɪ/", "闭音节短元音 i", "嘴巴微松，短促发 /ɪ/，见 C-i-C 直接拼读。", ["p", "i", "g"], 1, [("pig", "/pɪɡ/", "小猪"), ("big", "/bɪɡ/", "大的"), ("sit", "/sɪt/", "坐")], "pig, big, sit. A big pig can sit."),
            ("o → /ɒ/", "闭音节短元音 o", "嘴巴张圆，短促有力发 /ɒ/。", ["d", "o", "g"], 1, [("dog", "/dɒɡ/", "小狗"), ("box", "/bɒks/", "盒子"), ("hot", "/hɒt/", "热的")], "dog, box, hot. The dog sits by the box."),
            ("u → /ʌ/", "闭音节短元音 u", "口腔自然放松，短促轻发 /ʌ/。", ["b", "u", "s"], 1, [("bus", "/bʌs/", "公交车"), ("cup", "/kʌp/", "杯子"), ("sun", "/sʌn/", "太阳")], "bus, cup, sun. A yellow bus under the sun."),
        ],
    },
    {
        "id": "phonics-full-04",
        "order": 4,
        "title": "自然拼读 Unit 4：长元音字母组合（ai/ay · ee/ea · oa · oo）",
        "subtitle": "两元音同行，前一个发字母名",
        "items": [
            ("ai / ay → /eɪ/", "长元音组合 ai / ay", "ai 常在词中，ay 常在词尾，都发 /eɪ/。", ["r", "ai", "n"], 1, [("rain", "/reɪn/", "雨"), ("train", "/treɪn/", "火车"), ("play", "/pleɪ/", "玩")], "rain, train, play. We play after the rain."),
            ("ee / ea → /iː/", "长元音组合 ee / ea", "嘴角微笑拉长发 /iː/。", ["tr", "ee"], 1, [("tree", "/triː/", "树"), ("read", "/riːd/", "阅读"), ("green", "/ɡriːn/", "绿色的")], "tree, read, green. Read under the green tree."),
            ("oa / oo → /əʊ/ · /uː/", "长元音组合 oa 与 oo", "oa 发 /əʊ/（boat），oo 常发长 /uː/（moon）或短 /ʊ/（book）。", ["b", "oa", "t"], 1, [("boat", "/bəʊt/", "小船"), ("moon", "/muːn/", "月亮"), ("zoo", "/zuː/", "动物园")], "boat, moon, zoo. A little boat under the moon."),
        ],
    },
    {
        "id": "phonics-full-05",
        "order": 5,
        "title": "自然拼读 Unit 5：常见双辅音组合（sh / ch / th / ck / ng）",
        "subtitle": "两个辅音牵手发一个新声音",
        "items": [
            ("sh → /ʃ/", "双辅音 sh", "像“嘘”一样轻轻送气，嘴唇微翘。", ["sh", "ip"], 0, [("ship", "/ʃɪp/", "轮船"), ("fish", "/fɪʃ/", "鱼"), ("shop", "/ʃɒp/", "商店")], "ship, fish, shop. A big fish in the shop."),
            ("ch → /tʃ/", "双辅音 ch", "像小火车“吃吃”声，清脆有力。", ["ch", "air"], 0, [("chair", "/tʃeə/", "椅子"), ("lunch", "/lʌntʃ/", "午餐"), ("teach", "/tiːtʃ/", "教")], "chair, lunch, teach. Sit on the chair for lunch."),
            ("th / ck / ng", "高频组合 th / ck / ng", "th 轻咬舌尖，ck 发清脆 /k/，ng 发后鼻音 /ŋ/。", ["du", "ck"], 1, [("duck", "/dʌk/", "鸭子"), ("sing", "/sɪŋ/", "唱歌"), ("thank", "/θæŋk/", "感谢")], "duck, sing, thank. Thank you, little singing duck."),
        ],
    },
    {
        "id": "phonics-full-06",
        "order": 6,
        "title": "自然拼读 Unit 6：R 控制元音（ar / er / ir / or / ur）与双元音",
        "subtitle": "Bossy R 规律 · 见到元音+r 整体拼读",
        "items": [
            ("ar / or → /ɑː/ · /ɔː/", "Bossy R：ar 与 or", "r 在元音后面会改变元音发音：ar 读 /ɑː/，or 读 /ɔː/。", ["st", "ar"], 1, [("star", "/stɑː/", "星星"), ("park", "/pɑːk/", "公园"), ("fork", "/fɔːk/", "叉子")], "star, park, fork. Look at the bright star in the park."),
            ("er / ir / ur → /ɜː/", "Bossy R：er / ir / ur 三兄弟", "er、ir、ur 经常发同一个长卷舌音 /ɜː/。", ["b", "ir", "d"], 1, [("bird", "/bɜːd/", "小鸟"), ("girl", "/ɡɜːl/", "女孩"), ("nurse", "/nɜːs/", "护士")], "bird, girl, nurse. The girl sees a little bird."),
            ("oi/oy · ou/ow", "双元音拼读组合", "oi/oy 发 /ɔɪ/（boy, coin），ou/ow 常发 /aʊ/（house, cow）。", ["h", "ou", "se"], 1, [("house", "/haʊs/", "房子"), ("cow", "/kaʊ/", "奶牛"), ("toy", "/tɔɪ/", "玩具")], "house, cow, toy. A toy cow in the house."),
        ],
    },
]


def write_units(packs_dir: Path) -> int:
    """写出全部 48 国际音标与小学自然拼读全集课包。"""
    count = 0
    for u in IPA_UNITS:
        pack_dir = packs_dir / u["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        items = [
            _make_phonics_item(f"{u['id']}-i{idx}", *spec)
            for idx, spec in enumerate(u["items"], start=1)
        ]
        payload = {
            "id": u["id"],
            "version": "1.0.0",
            "stage": "cet4",
            "module": "phonetics",
            "book": "48 国际音标全集",
            "unit_order": u["order"],
            "title": u["title"],
            "subtitle": u["subtitle"],
            "items": items,
        }
        (pack_dir / "lesson.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        count += 1

    for u in PHONICS_UNITS:
        pack_dir = packs_dir / u["id"]
        pack_dir.mkdir(parents=True, exist_ok=True)
        items = [
            _make_phonics_item(f"{u['id']}-i{idx}", *spec)
            for idx, spec in enumerate(u["items"], start=1)
        ]
        payload = {
            "id": u["id"],
            "version": "1.0.0",
            "stage": "primary",
            "module": "phonetics",
            "book": "自然拼读 16 大类全集",
            "unit_order": u["order"],
            "title": u["title"],
            "subtitle": u["subtitle"],
            "items": items,
        }
        (pack_dir / "lesson.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        count += 1
    return count


def main() -> None:
    """执行音标与拼读全集生成。"""
    packs_dir = Path(__file__).resolve().parents[1] / "content" / "packs"
    total = write_units(packs_dir)
    print(f"Generated {total} full phonetics/phonics units (48 IPA + 16 Phonics categories).")


if __name__ == "__main__":
    main()
