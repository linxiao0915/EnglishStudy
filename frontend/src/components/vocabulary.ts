import type { LessonItem, VocabAnnotation } from '../types/models'

export interface StudyNotes {
  tag?: string
  collins?: number
  atlas?: boolean
  uk?: string
  us?: string
  examples?: [string, string][]
  level?: string
  phrases?: string[]
  tip?: string
  family?: string[]
  synonyms?: string[]
  antonyms?: string[]
  image?: string
}

export function examples(item: LessonItem): [string, string][] {
  if (item.examples_pairs?.length) return item.examples_pairs
  if (item.study?.examples?.length) return item.study.examples
  // 旧版雅思课包的 example 存放词典定义，translation 存放星级。
  if (!item.example || /^柯林斯|^IELTS 核心词/.test(item.translation || '')) return []
  return [[item.example, item.translation || '']]
}

export function annotation(item: LessonItem): VocabAnnotation {
  return {
    word: item.word || '',
    phonetic: item.phonetic || '',
    meaning: item.meaning || '',
    source_sentence: examples(item)[0]?.[0] || '',
  }
}
