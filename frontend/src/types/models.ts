/**
 * 前端核心领域模型、六大能力模块学习路径与课包题型定义。
 */

export type ModuleId = 'phonetics' | 'vocabulary' | 'grammar' | 'reading' | 'listening' | 'speaking'

export interface HealthStatus {
  status: string
  lan_mode: boolean
  passcode_required: boolean
  offline_tts_ready?: boolean
  offline_accents?: string[]
  offline_asr_ready?: boolean
  ecdict_ready?: boolean
}

export interface Profile {
  id: string
  name: string
  stage: string
  allowed_stages: string[]
  has_pin: boolean
  created_at: string
}

export interface LessonSummary {
  id: string
  version: string
  title: string
  subtitle: string
  book?: string
  stage: string
  module: ModuleId
  unit_order: number
  total_items: number
  completed_count: number
  completed_item_ids?: string[]
  percent: number
}

export interface ModulePathSummary {
  order: number
  id: ModuleId
  name: string
  en_name: string
  goal: string
  lesson_count: number
  completed_items: number
  total_items: number
  percent: number
  lessons: LessonSummary[]
}

export interface LearningPathResponse {
  today: Array<{module: ModuleId; stage: string; n: number; elapsed: number}>
  due_count: number
  date: string
  profile_id: string
  allowed_stages: string[]
  overall_percent: number
  completed_items: number
  total_items: number
  recommended_next: LessonSummary | null
  modules: ModulePathSummary[]
}

export interface VocabAnnotation {
  word: string
  phonetic: string
  meaning: string
  source_sentence: string
}

export interface QuizOption {
  id: string
  label?: string
  text?: string
  meaning?: string
  image?: string
}

export interface PassageSentence {
  start_ms?: number
  end_ms?: number
  id: string
  text: string
  translation: string
}

export interface PhonicsExample {
  word: string
  phonetic: string
  meaning: string
}

export interface GrammarExample {
  en: string
  cn: string
  note?: string
}

export interface ReadingQuestion {
  id: string
  category: string
  stem: string
  options: Array<{ id: string; text: string }>
  correct_option: string
  evidence_sentence_id: string
  analysis: string
}

export interface BankedClozeOption {
  id: string
  word: string
}

export interface BankedClozeBlank {
  no: number
  answer: string
  word: string
  analysis: string
}

export interface LessonItem {
  study?: import('../components/vocabulary').StudyNotes
  id: string
  type:
    | 'phonics_card'
    | 'vocab_drill'
    | 'grammar_lesson'
    | 'reading_comprehension'
    | 'banked_cloze'
    | 'listen_choose_image'
    | 'sentence_shadow'
    | 'passage_tap_word'
    | 'dictation'
  prompt: string
  time_limit_sec?: number
  rc_questions?: ReadingQuestion[]
  passage_text?: string
  word_bank?: BankedClozeOption[]
  blanks?: BankedClozeBlank[]
  audio?: string
  tts_text?: string
  text?: string
  translation?: string
  correct_option?: string
  options?: QuizOption[]
  sentences?: PassageSentence[]
  key_words?: VocabAnnotation[]
  answer_text?: string
  vocab?: VocabAnnotation[]
  // phonics_card
  symbol?: string
  rule_title?: string
  mouth_tip?: string
  segments?: string[]
  highlight_index?: number
  examples?: Array<PhonicsExample | GrammarExample>
  // vocab_drill
  word?: string
  phonetic?: string
  pos?: string
  core?: boolean
  meaning?: string
  example?: string
  examples_pairs?: Array<[string, string]>
  tip?: string
  root?: string
  affix?: string
  colloc?: Array<[string, string]>
  forms?: Array<[string, string, string?]>
  culture?: string
  story?: [string, string]
  // grammar_lesson
  explanation?: string
  formula?: string
  pitfall?: string
  chunks?: Array<{ text: string; role: 'subject' | 'verb' | 'object' | 'clause' | 'modifier'; label: string }>
  question?: string
  analysis?: string
}

export interface LessonPayload {
  id: string
  version: string
  stage: string
  module?: ModuleId
  unit_order?: number
  title: string
  subtitle?: string
  items: LessonItem[]
}

export interface LessonDetail {
  lesson: LessonPayload
  pack_dir: string
  completions: Record<string, { answer: Record<string, unknown>; completed_at: string }>
}

export interface VocabSource {
  lesson_id: string
  item_id: string
  meaning: string
  source_sentence: string
  created_at: string
}

export interface VocabCard {
  preview_seconds?: Record<'again' | 'hard' | 'good' | 'easy', number>
  today_misses?: number
  hard_count?: number
  id: number
  profile_id: string
  word: string
  normalized_word: string
  phonetic: string
  interval_days: number
  step_index: number
  next_review_at: string
  created_at: string
  sources: VocabSource[]
}

export interface FamiliaritySets {
  known: string[]
  learning: string[]
  mastered: string[]
}

export interface RecordingItem {
  id: string
  profile_id: string
  lesson_id: string
  item_id: string
  mime_type: string
  duration_ms: number
  created_at: string
}

export interface DictionaryLookupResult {
  found: boolean
  query: string
  word?: string
  phonetic?: string
  pos?: string
  meaning?: string
  definition?: string
  collins?: number
  oxford?: boolean
  tag?: string
  example?: string
}

export interface AIStatus {
  available: boolean
  models: string[]
  default_model: string
}

export interface WordEvalToken {
  expected: string
  spoken: string
  status: 'ok' | 'missed' | 'wrong' | 'extra'
}

export interface RecordingEvaluation {
  expected_text: string
  transcript: string
  accuracy_percent: number
  words: WordEvalToken[]
  feedback: string
  engine?: string
  avg_confidence?: number | null
  low_confidence_words?: Array<{ word: string; probability: number; start: number; end: number }>
  hesitations?: number[]
  speech_rate_wpm?: number | null
}

export interface HeatmapDay {
  date: string
  completions: number
  reviews: number
  total: number
  level: number
}

export interface HardWordItem {
  word: string
  phonetic: string
  meaning: string
  mistake_score: number
  interval_days: number
}

export interface StatsOverview {
  profile_id: string
  streak_days: number
  active_days: number
  retries: Array<{ lesson_id: string; item_id: string; title: string; module: ModuleId }>
  practice_ms: number
  total_completions: number
  total_reviews: number
  total_vocab: number
  maturity: {
    again_due: number
    learning: number
    young: number
    mature: number
  }
  heatmap: HeatmapDay[]
  hard_words: HardWordItem[]
}
