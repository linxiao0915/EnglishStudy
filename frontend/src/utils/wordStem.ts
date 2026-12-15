/**
 * 轻量英文词形还原（Lemmatization）与词族匹配工具（对标 Lute-v3 词汇熟悉度染色）。
 * 用于在阅读点词界面将复数（cities->city）、过去式/分词（absorbed->absorb, studied->study）、
 * 比较级（hotter->hot）及常见不规则动词与生词本、熟词库中的原形词双向对齐。
 */

const IRREGULAR_LEMMAS: Record<string, string> = {
  am: 'be', is: 'be', are: 'be', was: 'be', were: 'be', been: 'be', being: 'be',
  has: 'have', had: 'have', having: 'have',
  does: 'do', did: 'do', done: 'do',
  went: 'go', gone: 'go', goes: 'go',
  took: 'take', taken: 'take',
  made: 'make',
  saw: 'see', seen: 'see',
  came: 'come',
  knew: 'know', known: 'know',
  thought: 'think',
  found: 'find',
  gave: 'give', given: 'give',
  told: 'tell',
  felt: 'feel',
  became: 'become',
  left: 'leave',
  kept: 'keep',
  began: 'begin', begun: 'begin',
  wrote: 'write', written: 'write',
  stood: 'stand',
  heard: 'hear',
  brought: 'bring',
  bought: 'buy',
  taught: 'teach',
  caught: 'catch',
  spoke: 'speak', spoken: 'speak',
  chose: 'choose', chosen: 'choose',
  grew: 'grow', grown: 'grow',
  drew: 'draw', drawn: 'draw',
  flew: 'fly', flown: 'fly',
  threw: 'throw', thrown: 'throw',
  children: 'child', men: 'man', women: 'woman', teeth: 'tooth', feet: 'foot', mice: 'mouse',
  better: 'good', best: 'good', worse: 'bad', worst: 'bad',
}

/** 生成单词可能的原形候选列表（含原词小写本身），用于生词本与熟词集合的 O(1) 命中判定。 */
export function candidateLemmas(rawWord: string): string[] {
  const low = (rawWord || '').trim().toLowerCase().replace(/^'+|'+$/g, '')
  if (!low) return []
  const out = new Set<string>([low])
  if (IRREGULAR_LEMMAS[low]) {
    out.add(IRREGULAR_LEMMAS[low])
  }
  if (low.length <= 3) return Array.from(out)

  // 复数与第三人称单数：cities -> city, boxes -> box, trees -> tree
  if (low.endsWith('ies') && low.length > 4) {
    out.add(low.slice(0, -3) + 'y')
  }
  if (low.endsWith('ves') && low.length > 4) {
    out.add(low.slice(0, -3) + 'f')
    out.add(low.slice(0, -3) + 'fe')
  }
  if (low.endsWith('es') && low.length > 3) {
    out.add(low.slice(0, -2))
    out.add(low.slice(0, -1))
  } else if (low.endsWith('s') && !low.endsWith('ss') && !low.endsWith('us') && !low.endsWith('is')) {
    out.add(low.slice(0, -1))
  }

  // 过去式/过去分词：studied -> study, stopped -> stop, absorbed -> absorb, liked -> like
  if (low.endsWith('ied') && low.length > 4) {
    out.add(low.slice(0, -3) + 'y')
  } else if (low.endsWith('ed') && low.length > 4) {
    const stem = low.slice(0, -2)
    out.add(stem)
    out.add(stem + 'e')
    if (stem.length >= 3 && stem[stem.length - 1] === stem[stem.length - 2]) {
      out.add(stem.slice(0, -1))
    }
  }

  // 现在分词：studying -> study, running -> run, making -> make
  if (low.endsWith('ing') && low.length > 5) {
    const stem = low.slice(0, -3)
    out.add(stem)
    out.add(stem + 'e')
    if (stem.length >= 3 && stem[stem.length - 1] === stem[stem.length - 2]) {
      out.add(stem.slice(0, -1))
    }
  }

  // 比较级/最高级：hotter -> hot, happiest -> happy, larger -> large
  if (low.endsWith('ier') && low.length > 4) {
    out.add(low.slice(0, -3) + 'y')
  } else if (low.endsWith('iest') && low.length > 5) {
    out.add(low.slice(0, -4) + 'y')
  } else if (low.endsWith('er') && low.length > 4) {
    const stem = low.slice(0, -2)
    out.add(stem)
    out.add(stem + 'e')
    if (stem.length >= 3 && stem[stem.length - 1] === stem[stem.length - 2]) {
      out.add(stem.slice(0, -1))
    }
  } else if (low.endsWith('est') && low.length > 5) {
    const stem = low.slice(0, -3)
    out.add(stem)
    out.add(stem + 'e')
    if (stem.length >= 3 && stem[stem.length - 1] === stem[stem.length - 2]) {
      out.add(stem.slice(0, -1))
    }
  }

  return Array.from(out)
}

/** 约 140 个最基础功能词（冠词、代词、核心介词/助动词），在计算文章阅读覆盖率时默认视为基础已知词。 */
export const CORE_FUNCTION_WORDS = new Set<string>([
  'a', 'an', 'the', 'and', 'or', 'but', 'if', 'so', 'as', 'at', 'by', 'for', 'from', 'in', 'into',
  'of', 'on', 'onto', 'out', 'over', 'to', 'up', 'with', 'about', 'after', 'before', 'between',
  'under', 'without', 'within', 'through', 'during', 'than', 'then', 'that', 'this', 'these',
  'those', 'it', 'its', 'i', 'me', 'my', 'mine', 'we', 'us', 'our', 'ours', 'you', 'your', 'yours',
  'he', 'him', 'his', 'she', 'her', 'hers', 'they', 'them', 'their', 'theirs', 'who', 'whom',
  'whose', 'which', 'what', 'where', 'when', 'why', 'how', 'be', 'am', 'is', 'are', 'was', 'were',
  'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'done', 'can', 'could', 'will',
  'would', 'shall', 'should', 'may', 'might', 'must', 'not', 'no', 'yes', 'all', 'any', 'some',
  'many', 'much', 'more', 'most', 'other', 'such', 'only', 'own', 'same', 'too', 'very', 'just',
  'now', 'here', 'there', 'also', 'well', 'back', 'even', 'still', 'way', 'new', 'one', 'two', 'three',
])

export type WordFamiliarity = 'known' | 'mastered' | 'learning' | 'keyword' | 'unseen'

export function classifyWordFamiliarity(
  rawWord: string,
  sets: {
    knownSet: Set<string>
    masteredSet: Set<string>
    learningSet: Set<string>
    keyWordMap: Map<string, unknown>
  },
): WordFamiliarity {
  const candidates = candidateLemmas(rawWord)
  for (const c of candidates) {
    if (sets.knownSet.has(c)) return 'known'
  }
  for (const c of candidates) {
    if (sets.masteredSet.has(c)) return 'mastered'
  }
  for (const c of candidates) {
    if (sets.learningSet.has(c)) return 'learning'
  }
  for (const c of candidates) {
    if (sets.keyWordMap.has(c)) return 'keyword'
  }
  return 'unseen'
}
