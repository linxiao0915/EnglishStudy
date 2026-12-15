/**
 * Harper 离线 WebAssembly 英语语法与拼写检查封装模块。
 * 基于开源项目 Automattic/harper (Apache-2.0)，100% 浏览器本地运行，零云端数据上传。
 */
import { Dialect, LocalLinter, SuggestionKind } from 'harper.js'
import { binary } from 'harper.js/binary'
import cetWritingPrompts from '../data/cetWritingPrompts.json'
import cetTranslationPrompts from '../data/cetTranslationPrompts.json'

export interface WritingSuggestion {
  label: string
  kind: SuggestionKind
  replacement: string
}

export interface WritingIssue {
  id: string
  problemText: string
  kind: string
  message: string
  start: number
  end: number
  suggestions: WritingSuggestion[]
}

export interface WritingPromptPreset {
  id: string
  title: string
  stageLabel: string
  targetWords: number
  instruction: string
  sampleWithErrors: string
  modelEssay?: string
}

export const PRIMARY_PROMPTS: WritingPromptPreset[] = [
  {
    id: 'primary-day',
    title: '小学日记：My Happy Weekend',
    stageLabel: '小学 3–6 年级',
    targetWords: 45,
    instruction: '用 4–6 句简单英语写一写你的周末活动（可使用一般现在时或一般过去时）。',
    sampleWithErrors:
      'Yesterday I go to the park with my freind. We played football and eat an apple. It was a very happy day and i want to go there again.',
  },
  {
    id: 'primary-schoolbag',
    title: '看图写话：My Schoolbag',
    stageLabel: '小学 3–6 年级',
    targetWords: 40,
    instruction: '介绍一下你的书包颜色以及里面有哪些文具和课本。',
    sampleWithErrors:
      'I have a new blue schoolbag. There is three books and a ruler in it. I likes my schoolbag very much because it is big and usefull.',
  },
]

export const EXAM_PROMPTS: WritingPromptPreset[] = [
  {
    id: 'cet4-ai',
    title: 'CET-4 / CET-6 议论文：AI Tools in University Study',
    stageLabel: '大学四六级',
    targetWords: 150,
    instruction: 'Write an essay on whether university students should rely on AI tools for daily study (120–180 words).',
    sampleWithErrors:
      'In recent years, artificial intelligence have become increasingly popular among college students. Some people argues that AI tools makes learning much more efficient, while others worry about academic integrity. In my opinion, students should use these technology wisely as an assistant rather then a replacement for independent thinking.',
  },
  {
    id: 'ielts-remote',
    title: '雅思 Task 2 · Remote Work & Urban Life',
    stageLabel: '雅思议论文',
    targetWords: 250,
    instruction: 'Discuss the advantages and disadvantages of remote working for both employees and cities (250+ words).',
    sampleWithErrors:
      'Remote working has reshaped modern career paths across the world. On the one hand, employees saves hours of daily commuting and enjoy better work-life balance. On the other hand, lacking of face-to-face communication can weaken team cohesion and lead to isolation.',
  },
  {
    id: 'ielts-report', title: '雅思 Task 1 · 通勤调查', stageLabel: '雅思图表描述', targetWords: 150,
    instruction: '某校学生通勤方式占比（2015 → 2025）：公交 40% → 30%，骑车 15% → 35%，步行 25% → 25%，汽车 20% → 10%。用英文概括主要变化并比较各项数据，至少 150 词。数据为练习虚构。',
    sampleWithErrors: 'The share of students who cycle have increased by 20 percentage points. Walking were unchanged.',
  },
  {
    id: 'cet-translate', title: '四六级 · 段落翻译', stageLabel: '汉译英', targetWords: 70,
    instruction: '请翻译成英文。过去，居民要到市中心才能借书。如今，许多社区都设立了小型图书馆。读者可以在网上预约图书，在家附近领取。对工作繁忙的人来说，延长开放时间和增加藏书一样重要。',
    sampleWithErrors: 'In the past, residents has to travel to the city center to borrow book. Today many neighborhoods have small libraries.',
  },
  {
    id: 'toefl-discussion', title: '托福 · 校园讨论', stageLabel: '学术讨论练习', targetWords: 100,
    instruction: 'Should a university replace some parking spaces with gardens? Mira values shade and outdoor study space. Leo worries about commuters. Respond to one of them and add an example of your own.',
    sampleWithErrors: 'I agree with Mira because gardens makes campuses more pleasant. However, students who drives need another option.',
  },
  ...(cetWritingPrompts as Array<{
    id: string
    stageLabel: string
    title: string
    prompt: string
    targetWords: number
    modelEssay?: string
  }>).map((item) => ({
    id: item.id,
    title: item.title,
    stageLabel: item.stageLabel,
    targetWords: item.targetWords,
    instruction: item.prompt,
    sampleWithErrors:
      'In recent years, this topic have drawn wide public attention. Many students thinks it is very usefull to practice daily.',
    modelEssay: item.modelEssay || '',
  })),
  ...(cetTranslationPrompts as Array<{
    id: string
    stageLabel: string
    title: string
    prompt: string
    targetWords: number
    modelEssay?: string
  }>).map((item) => ({
    id: item.id,
    title: item.title,
    stageLabel: item.stageLabel,
    targetWords: item.targetWords,
    instruction: item.prompt,
    sampleWithErrors:
      'In Chinese traditional culture, giving gift between friends and relatives are an important etiquette.',
    modelEssay: item.modelEssay || '',
  })),
]

let sharedLinter: LocalLinter | null = null
let activeDialect: Dialect = Dialect.American

async function ensureLinter(dialect: Dialect): Promise<LocalLinter> {
  if (!sharedLinter) {
    sharedLinter = new LocalLinter({ binary, dialect })
    await sharedLinter.setup()
    activeDialect = dialect
  } else if (activeDialect !== dialect) {
    await sharedLinter.setDialect(dialect)
    activeDialect = dialect
  }
  return sharedLinter
}

/**
 * 使用 Harper 本地 WASM 引擎检查英文文本并返回结构化问题列表。
 */
export async function runOfflineGrammarCheck(
  text: string,
  dialectMode: 'us' | 'uk' = 'us',
): Promise<WritingIssue[]> {
  if (!text.trim()) return []
  const dialect = dialectMode === 'uk' ? Dialect.British : Dialect.American
  const linter = await ensureLinter(dialect)
  const rawLints = await linter.lint(text, { language: 'plaintext' })
  const issues: WritingIssue[] = []

  try {
    rawLints.forEach((lint, idx) => {
      const span = lint.span()
      const rawSuggestions = lint.suggestions()
      const suggestions: WritingSuggestion[] = rawSuggestions.map((sug) => {
        const kind = sug.kind()
        const replacement = sug.get_replacement_text()
        const label =
          kind === SuggestionKind.Remove
            ? '删除该词'
            : kind === SuggestionKind.InsertAfter
              ? `后接「${replacement}」`
              : `改为「${replacement}」`
        sug.free()
        return { label, kind, replacement }
      })

      issues.push({
        id: `${span.start}-${span.end}-${idx}`,
        problemText: lint.get_problem_text(),
        kind: lint.lint_kind_pretty(),
        message: lint.message(),
        start: span.start,
        end: span.end,
        suggestions,
      })
      span.free()
    })
  } finally {
    rawLints.forEach((lint) => lint.free())
  }

  return issues
}

/**
 * 将单条 Harper 建议直接应用到原文本并返回修正后的字符串。
 */
export function applySuggestionToText(
  text: string,
  issue: WritingIssue,
  suggestion: WritingSuggestion,
): string {
  const before = text.slice(0, issue.start)
  const after = text.slice(issue.end)
  if (suggestion.kind === SuggestionKind.Remove) {
    return `${before}${after}`.replace(/  +/g, ' ')
  }
  if (suggestion.kind === SuggestionKind.InsertAfter) {
    return `${before}${text.slice(issue.start, issue.end)}${suggestion.replacement}${after}`
  }
  return `${before}${suggestion.replacement}${after}`
}
