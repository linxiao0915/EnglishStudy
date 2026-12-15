/**
 * 四六级 / 雅思托福系统语法专题静态数据表。
 * 融合开源方法论：旋元佑《语法俱乐部》(llwslc/grammar-club) 单句-复句-简化子句体系、
 * 16 种时态 4×4 逻辑矩阵 (anzhehong/English-Tense & mahavivo/logical-grammar) 与
 * 主干成分着色拆解法 (lzw10168/sentence-structure)。
 */

export type ChunkRole = 'subject' | 'verb' | 'object' | 'clause' | 'modifier'

export interface SentenceChunk {
  text: string
  role: ChunkRole
  label: string
}

export interface SimplePatternItem {
  code: string
  name: string
  formula: string
  tip: string
  chunks: SentenceChunk[]
  translation: string
}

export interface TenseCell {
  id: string
  time: 'past' | 'present' | 'future' | 'past_future'
  aspect: 'simple' | 'continuous' | 'perfect' | 'perfect_continuous'
  name: string
  enName: string
  formula: string
  examCore: boolean
  meaning: string
  signals: string
  example: string
  translation: string
  pitfall: string
}

export interface LongSentenceCase {
  id: string
  tag: string
  title: string
  fullText: string
  skeleton: string
  translation: string
  steps: string[]
  chunks: SentenceChunk[]
}

export const CHUNK_LEGEND: Array<{ role: ChunkRole; label: string }> = [
  { role: 'subject', label: '核心主语' },
  { role: 'verb', label: '主句谓语' },
  { role: 'object', label: '核心宾语/表语' },
  { role: 'clause', label: '从句骨架' },
  { role: 'modifier', label: '修饰语/插入语/非谓语（可剥离）' },
]

export const SIMPLE_PATTERNS: SimplePatternItem[] = [
  {
    code: 'SV',
    name: '主谓结构（不及物动词）',
    formula: 'S + Vi (+ 状语)',
    tip: '不及物动词本身意思完整，后面不直接接宾语；若要接名词必须先加介词。',
    chunks: [
      { text: 'Global temperatures', role: 'subject', label: '主语' },
      { text: 'have risen', role: 'verb', label: '不及物谓语' },
      { text: 'sharply over the past fifty years.', role: 'modifier', label: '方式+时间状语' },
    ],
    translation: '过去五十年里全球气温急剧上升。',
  },
  {
    code: 'SVP',
    name: '主系表结构（状态与属性）',
    formula: 'S + Linking Verb (be / remain / seem / prove) + Predicative',
    tip: '雅思/托福写作高频：用 remain / prove / appear 替换平淡的 is/are，立刻提升学术感。',
    chunks: [
      { text: 'The long-term impact', role: 'subject', label: '核心主语' },
      { text: 'of remote education', role: 'modifier', label: '介词短语定语' },
      { text: 'remains', role: 'verb', label: '系动词' },
      { text: 'controversial.', role: 'object', label: '形容词表语' },
    ],
    translation: '远程教育的长期影响仍存争议。',
  },
  {
    code: 'SVO',
    name: '主谓宾结构（及物动词）',
    formula: 'S + Vt + O',
    tip: '英语学术文章 70% 以上的主干骨架：抓住“谁做了什么事”，长难句就懂了八成。',
    chunks: [
      { text: 'Spaced repetition', role: 'subject', label: '主语' },
      { text: 'dramatically strengthens', role: 'verb', label: '及物谓语' },
      { text: 'long-term memory retention.', role: 'object', label: '宾语' },
    ],
    translation: '间隔重复显著增强长期记忆保持率。',
  },
  {
    code: 'SVOO',
    name: '主谓双宾结构（给予/提供）',
    formula: 'S + Vt + Indirect Object (人) + Direct Object (物)',
    tip: '高频动词：offer, grant, deny, afford, provide (+ sb with sth)。两个宾语之间不是“等于”关系。',
    chunks: [
      { text: 'Open-source tools', role: 'subject', label: '主语' },
      { text: 'offer', role: 'verb', label: '谓语' },
      { text: 'self-learners', role: 'object', label: '间接宾语' },
      { text: 'affordable access to high-quality corpora.', role: 'object', label: '直接宾语' },
    ],
    translation: '开源工具为自学者提供了低成本获取高质量语料的途径。',
  },
  {
    code: 'SVOC',
    name: '主谓宾补结构（使某人/某物变成……）',
    formula: 'S + Vt (make / find / consider / render) + O + Complement',
    tip: '判断秘诀：在 O 与 C 之间加上 be 动词语义通顺！作文高分杀手锏：render sth obsolete / make it possible to...。',
    chunks: [
      { text: 'Automated feedback', role: 'subject', label: '主语' },
      { text: 'makes', role: 'verb', label: '谓语' },
      { text: 'daily writing practice', role: 'object', label: '宾语' },
      { text: 'far more sustainable.', role: 'object', label: '宾语补足语' },
    ],
    translation: '自动化反馈让日常写作练习更容易坚持下去。',
  },
]

export const TIME_ROWS: Array<{ id: TenseCell['time']; label: string }> = [
  { id: 'present', label: '现在 (Present)' },
  { id: 'past', label: '过去 (Past)' },
  { id: 'future', label: '将来 (Future)' },
  { id: 'past_future', label: '过去将来 (Past Future)' },
]

export const ASPECT_COLS: Array<{ id: TenseCell['aspect']; label: string }> = [
  { id: 'simple', label: '一般 (Simple)' },
  { id: 'continuous', label: '进行 (Continuous)' },
  { id: 'perfect', label: '完成 (Perfect)' },
  { id: 'perfect_continuous', label: '完成进行 (Perf. Cont.)' },
]

export const TENSE_MATRIX: TenseCell[] = [
  // Present
  {
    id: 'present-simple',
    time: 'present',
    aspect: 'simple',
    name: '一般现在时',
    enName: 'Present Simple',
    formula: 'do / does (三单加 -s)',
    examCore: true,
    meaning: '客观真理、学术结论、规律习惯，以及条件/时间状语从句中的“主将从现”。',
    signals: 'often, generally, research shows, unless / if 从句',
    example: 'Consistent exposure to authentic audio improves listening comprehension.',
    translation: '持续接触真实音频能提高听力理解能力。',
    pitfall: '主语后接长介词短语时容易漏掉三单 -s（主谓一致必考点）。',
  },
  {
    id: 'present-continuous',
    time: 'present',
    aspect: 'continuous',
    name: '现在进行时',
    enName: 'Present Continuous',
    formula: 'am / is / are + V-ing',
    examCore: true,
    meaning: '此刻正在发生，或现阶段正在持续演变的大趋势（雅思大作文开头段极常用）。',
    signals: 'currently, increasingly, nowadays, at present',
    example: 'Artificial intelligence is reshaping how universities evaluate essays.',
    translation: '人工智能正在重塑大学评估论文的方式。',
    pitfall: '表示状态/拥有的动词（know, belong, contain, believe）通常不用进行时。',
  },
  {
    id: 'present-perfect',
    time: 'present',
    aspect: 'perfect',
    name: '现在完成时',
    enName: 'Present Perfect',
    formula: 'have / has + V-ed (过去分词)',
    examCore: true,
    meaning: '动作发生在过去，但结果/影响延续至今，或从过去一直持续到现在。',
    signals: 'since + 过去点, over the past decade, so far, recently',
    example: 'Over the past decade, digital libraries have transformed academic research.',
    translation: '过去十年里，数字图书馆彻底改变了学术研究。',
    pitfall: '绝不能和明确的过去时间点（in 2018, yesterday）连用！出现 in 2018 必须改用一般过去时。',
  },
  {
    id: 'present-perfect-continuous',
    time: 'present',
    aspect: 'perfect_continuous',
    name: '现在完成进行时',
    enName: 'Present Perfect Continuous',
    formula: 'have / has + been + V-ing',
    examCore: true,
    meaning: '从过去某时开始一直持续到现在，并且此刻仍在继续（强调动作持续过程）。',
    signals: 'for years, all morning, since 2020',
    example: 'Climate scientists have been tracking glacial retreat for decades.',
    translation: '气候科学家几十年来一直在追踪冰川退缩。',
    pitfall: '若强调整个动作已完成的“次数/数量”（如 wrote three papers），应改用现在完成时。',
  },
  // Past
  {
    id: 'past-simple',
    time: 'past',
    aspect: 'simple',
    name: '一般过去时',
    enName: 'Past Simple',
    formula: 'V-ed / 不规则过去式',
    examCore: true,
    meaning: '过去特定时间发生且已结束的动作或历史事实（雅思小作文历年数据必用）。',
    signals: 'in 2015, last year, ago, historically',
    example: 'Between 2010 and 2020, urban transit ridership rose by 35 percent.',
    translation: '2010 至 2020 年间，城市公交客流量增长了 35%。',
    pitfall: '雅思柱状图/折线图只要年份在过去，全文数据描述必须统一用一般过去时！',
  },
  {
    id: 'past-continuous',
    time: 'past',
    aspect: 'continuous',
    name: '过去进行时',
    enName: 'Past Continuous',
    formula: 'was / were + V-ing',
    examCore: false,
    meaning: '过去某一时刻正在进行的动作，常作为另一个突然事件（when + 过去式）的背景。',
    signals: 'at that moment, while, when + 过去动作',
    example: 'The team was testing the prototype when the power failed.',
    translation: '停电时团队正在测试原型机。',
    pitfall: '短动作打断长背景：背景用 was/were doing，打断事件用一般过去时。',
  },
  {
    id: 'past-perfect',
    time: 'past',
    aspect: 'perfect',
    name: '过去完成时',
    enName: 'Past Perfect',
    formula: 'had + V-ed (过去分词)',
    examCore: true,
    meaning: '“过去的过去”：在过去某个参照时间点之前就已经完成的动作。',
    signals: 'by the time + 过去式, before 2010, until then',
    example: 'By the time the policy took effect, emissions had already peaked.',
    translation: '到政策生效时，排放量早已达到峰值。',
    pitfall: '必须有一个“过去参照点”才能用 had done；孤立说过去某事只用一般过去时。',
  },
  {
    id: 'past-perfect-continuous',
    time: 'past',
    aspect: 'perfect_continuous',
    name: '过去完成进行时',
    enName: 'Past Perfect Continuous',
    formula: 'had + been + V-ing',
    examCore: false,
    meaning: '在过去某点之前一直在持续进行的动作。',
    signals: 'for two hours before..., by the time',
    example: 'She had been practicing shadowing for months before her IELTS interview.',
    translation: '在雅思口语考试前，她已经连续练习跟读好几个月了。',
    pitfall: '阅读能看懂“过去某点前一直持续”即可，写作中优先保证一般过去和过去完成准确。',
  },
  // Future
  {
    id: 'future-simple',
    time: 'future',
    aspect: 'simple',
    name: '一般将来时',
    enName: 'Future Simple',
    formula: 'will / be going to + V原形',
    examCore: true,
    meaning: '对未来的预测、趋势展望或意愿（雅思大作文结尾展望常用）。',
    signals: 'in the coming decades, eventually, soon',
    example: 'Renewable energy will inevitably replace coal in power generation.',
    translation: '可再生能源终将在发电领域取代煤炭。',
    pitfall: '在 if / when / unless 引导的状语从句中不能用 will，必须“主将从现”。',
  },
  {
    id: 'future-continuous',
    time: 'future',
    aspect: 'continuous',
    name: '将来进行时',
    enName: 'Future Continuous',
    formula: 'will + be + V-ing',
    examCore: false,
    meaning: '将来某一时刻正在进行的动作，或委婉礼貌询问对方计划。',
    signals: 'this time tomorrow, in 2035',
    example: 'This time next year, millions of commuters will be using autonomous shuttles.',
    translation: '明年这个时候，数百万通勤者将正在乘坐自动驾驶接驳车。',
    pitfall: '注意不要漏掉 be 动词写成 will using。',
  },
  {
    id: 'future-perfect',
    time: 'future',
    aspect: 'perfect',
    name: '将来完成时',
    enName: 'Future Perfect',
    formula: 'will + have + V-ed',
    examCore: true,
    meaning: '到将来某个截止时间点“将会已经完成”（雅思小作文未来预测图高分加分时态）。',
    signals: 'by 2030, by the end of this century',
    example: 'By 2035, electric vehicles will have accounted for half of all new car sales.',
    translation: '到 2035 年，电动汽车将已占所有新车销量的一半。',
    pitfall: 'by + 过去年份 → had done；by + 未来年份 → will have done。',
  },
  {
    id: 'future-perfect-continuous',
    time: 'future',
    aspect: 'perfect_continuous',
    name: '将来完成进行时',
    enName: 'Future Perfect Continuous',
    formula: 'will + have + been + V-ing',
    examCore: false,
    meaning: '到将来某点时，某动作已持续了多长时间且还会继续。',
    signals: 'by next June ... for ten years',
    example: 'By next autumn, she will have been teaching linguistics for ten years.',
    translation: '到明年秋天，她教语言学就满十年了。',
    pitfall: '极少在考场主动输出，阅读时拆成 will(将) + have(已) + been doing(一直在做) 即可秒懂。',
  },
  // Past Future
  {
    id: 'past-future-simple',
    time: 'past_future',
    aspect: 'simple',
    name: '过去将来时',
    enName: 'Past Future Simple',
    formula: 'would / was going to + V原形',
    examCore: false,
    meaning: '站在过去视角看“当时认为将来会发生的事”，常用于宾语从句时态呼应。',
    signals: 'said that... would, predicted that... would',
    example: 'Analysts predicted that remote work would persist after the recovery.',
    translation: '分析师曾预测远程办公在复苏后会持续存在。',
    pitfall: '主句谓语是过去时（said / believed），宾语从句里的 will 通常呼应为 would。',
  },
  {
    id: 'past-future-continuous',
    time: 'past_future',
    aspect: 'continuous',
    name: '过去将来进行时',
    enName: 'Past Future Continuous',
    formula: 'would + be + V-ing',
    examCore: false,
    meaning: '站在过去视角预测之后某刻正在进行的动作。',
    signals: 'knew that ... would be doing',
    example: 'He knew he would be revising grammar notes all weekend.',
    translation: '他当时知道自己整个周末都会在复习语法笔记。',
    pitfall: '阅读中按字面组合理解即可（would 将 + be doing 正在做）。',
  },
  {
    id: 'past-future-perfect',
    time: 'past_future',
    aspect: 'perfect',
    name: '过去将来完成时',
    enName: 'Past Future Perfect',
    formula: 'would + have + V-ed',
    examCore: true,
    meaning: '对过去事实的虚拟语气主句核心结构（“本会已经……”）。',
    signals: 'If + had done, ... would have done; without / but for',
    example: 'Without consistent review, they would have forgotten most terms.',
    translation: '如果没有持续复习，他们早就把大部分术语忘光了。',
    pitfall: '四六级/考研高频虚拟语气结构！看到 would have done 立刻反应“与过去事实相反”。',
  },
  {
    id: 'past-future-perfect-continuous',
    time: 'past_future',
    aspect: 'perfect_continuous',
    name: '过去将来完成进行时',
    enName: 'Past Future Perfect Continuous',
    formula: 'would + have + been + V-ing',
    examCore: false,
    meaning: '过去视角下到某时为止一直持续的动作（理论完备，实考罕见）。',
    signals: 'said that by then ... would have been doing',
    example: 'She noted that by May they would have been running the lab for five years.',
    translation: '她提到到五月时他们就已经连续运营实验室五年了。',
    pitfall: '理解“时间×状态”组合规律即可，无需死记硬背。',
  },
]

export const LONG_SENTENCE_CASES: LongSentenceCase[] = [
  {
    id: 'ls-1',
    tag: 'CET-6 / 雅思阅读高频',
    title: '案例 1：定语从句 + 过去分词插入语 + 宾语从句',
    fullText:
      'Researchers who tracked adult learners over two years found that consistent listening practice, combined with spaced repetition, yields far higher retention than cramming.',
    skeleton: 'Researchers found that consistent listening practice yields far higher retention.',
    translation: '追踪成人学习者两年的研究人员发现：持续的听力练习结合间隔重复，比突击背诵带来高得多的记忆保持率。',
    steps: [
      '找谓语：全句有 tracked、found、yields 三个谓语动词，其中 tracked 在 who 定语从句中，yields 在 that 宾语从句中，只有 found 是主句唯一核心谓语。',
      '剥离修饰：把 who 定语从句与双逗号插入的过去分词短语 combined with spaced repetition 放入括号。',
      '提主干：主句瞬间压缩为 Researchers found that practice yields higher retention。',
    ],
    chunks: [
      { text: 'Researchers', role: 'subject', label: '主句主语' },
      { text: 'who tracked adult learners over two years', role: 'modifier', label: 'who 定语从句（修饰主语）' },
      { text: 'found', role: 'verb', label: '主句谓语' },
      { text: 'that consistent listening practice', role: 'clause', label: 'that 宾语从句主语' },
      { text: ', combined with spaced repetition,', role: 'modifier', label: '过去分词插入语（可剥离）' },
      { text: 'yields far higher retention than cramming.', role: 'clause', label: '宾语从句谓语+宾语' },
    ],
  },
  {
    id: 'ls-2',
    tag: 'TOEFL / 雅思阅读核心',
    title: '案例 2：While 让步从句 + 过去分词后置定语 + 嵌套定语从句',
    fullText:
      'While digital dictionaries offer instant definitions, studies conducted across multiple universities demonstrate that learners who infer meaning from context retain vocabulary far longer.',
    skeleton: 'Studies demonstrate that learners retain vocabulary far longer.',
    translation: '尽管电子词典提供即时释义，但多所大学开展的研究表明，从语境中推断词义的学习者记住词汇的时间要长得多。',
    steps: [
      '切让步：While 引导的让步从句到逗号处结束，只是铺垫背景，不是作者核心结论。',
      '防陷阱：conducted across multiple universities 是过去分词后置定语，不是谓语！真正的主句谓语是 demonstrate。',
      '提主干：核心论点是 Studies demonstrate that learners retain vocabulary longer。',
    ],
    chunks: [
      { text: 'While digital dictionaries offer instant definitions,', role: 'modifier', label: 'While 让步状语从句' },
      { text: 'studies', role: 'subject', label: '主句主语' },
      { text: 'conducted across multiple universities', role: 'modifier', label: '过去分词后置定语' },
      { text: 'demonstrate', role: 'verb', label: '主句谓语' },
      { text: 'that learners', role: 'clause', label: '宾语从句主语' },
      { text: 'who infer meaning from context', role: 'modifier', label: 'who 定语从句' },
      { text: 'retain vocabulary far longer.', role: 'clause', label: '宾语从句谓语+宾语' },
    ],
  },
  {
    id: 'ls-3',
    tag: '托福学术阅读高频',
    title: '案例 3：同位语从句 + 介词短语多重修饰',
    fullText:
      'The widespread assumption that early bilingualism confuses young children has been thoroughly overturned by neuroimaging evidence gathered over the last three decades.',
    skeleton: 'The assumption has been overturned by neuroimaging evidence.',
    translation: '认为早期双语会混淆儿童思维的普遍假设，已被过去三十年收集的神经影像学证据彻底推翻。',
    steps: [
      '辨从句：assumption 后的 that 从句主谓宾完整，是同位语从句，专门解释“是什么假设”。',
      '找真谓语：直到 has been thoroughly overturned 才出现主句的现在完成被动谓语。',
      '剥尾修饰：gathered over the last three decades 为过去分词后置定语修饰 evidence。',
    ],
    chunks: [
      { text: 'The widespread assumption', role: 'subject', label: '主句主语' },
      { text: 'that early bilingualism confuses young children', role: 'clause', label: 'that 同位语从句' },
      { text: 'has been thoroughly overturned', role: 'verb', label: '主句谓语（完成被动）' },
      { text: 'by neuroimaging evidence', role: 'object', label: 'by 施动者' },
      { text: 'gathered over the last three decades.', role: 'modifier', label: '过去分词后置定语' },
    ],
  },
  {
    id: 'ls-4',
    tag: '四六级 / 雅思写作高分句型',
    title: '案例 4：Not only 部分倒装 + 动名词作主语',
    fullText:
      'Not only does daily shadowing of authentic dialogues sharpen phonetic perception, but it also builds automatic sentence-level fluency without rote memorization.',
    skeleton: 'Daily shadowing sharpens phonetic perception, and it builds fluency.',
    translation: '每天跟读真实对话不仅能磨砺语音感知力，还能在不死记硬背的情况下建立自动化的句子级流利度。',
    steps: [
      '还原倒装：Not only 放句首导致前半句部分倒装（does 提前），还原为正常语序即 daily shadowing sharpens...。',
      '抓并列：but it also builds... 是并列后半句，保持正常语序。',
      '学迁移：可在雅思/四六级写作中直接套用 Not only does [动名词短语] + V原形, but it also...。',
    ],
    chunks: [
      { text: 'Not only does', role: 'modifier', label: '否定词引发部分倒装' },
      { text: 'daily shadowing', role: 'subject', label: '前半句主语' },
      { text: 'of authentic dialogues', role: 'modifier', label: '介词短语定语' },
      { text: 'sharpen', role: 'verb', label: '前半句谓语' },
      { text: 'phonetic perception,', role: 'object', label: '前半句宾语' },
      { text: 'but it also builds automatic sentence-level fluency', role: 'clause', label: '并列后半句主干' },
      { text: 'without rote memorization.', role: 'modifier', label: '方式状语' },
    ],
  },
  {
    id: 'ls-5',
    tag: '雅思 / 考研学术长难句',
    title: '案例 5：形式主语 It + 虚拟语气 + 目的不定式',
    fullText:
      'It is imperative that public schools allocate dedicated funding to equip classrooms with interactive audio tools rather than relying solely on printed worksheets.',
    skeleton: 'It is imperative that public schools allocate funding.',
    translation: '公立学校必须拨出专项资金，为教室配备交互式音频工具，而不仅仅依赖纸质练习题。',
    steps: [
      '认骨架：It is imperative that... 是形式主语结构，真正主语是后面的 that 从句。',
      '辨虚拟：imperative 后的 that 从句省略了 should，谓语直接用原形 allocate。',
      '剥目的：to equip... 为不定式目的状语，rather than relying... 表对比取舍。',
    ],
    chunks: [
      { text: 'It', role: 'subject', label: '形式主语' },
      { text: 'is imperative', role: 'verb', label: '主句系表' },
      { text: 'that public schools allocate dedicated funding', role: 'clause', label: '真正主语从句（虚拟原形）' },
      { text: 'to equip classrooms with interactive audio tools', role: 'modifier', label: '不定式目的状语' },
      { text: 'rather than relying solely on printed worksheets.', role: 'modifier', label: '对比短语' },
    ],
  },
]
