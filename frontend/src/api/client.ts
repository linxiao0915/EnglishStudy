/**
 * 统一 REST API 客户端模块。
 * 所有跨设备数据均经由后端 API 持久化至 Windows 端 SQLite。
 */

import { ref } from 'vue'
import type {
  AIStatus,
  DictionaryLookupResult,
  FamiliaritySets,
  HealthStatus,
  LearningPathResponse,
  LessonDetail,
  LessonSummary,
  Profile,
  RecordingEvaluation,
  RecordingItem,
  StatsOverview,
  VocabCard,
} from '../types/models'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: 'include',
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers ?? {}),
    },
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const data = await res.json()
      if (typeof data?.detail === 'string') {
        detail = data.detail
      } else if (Array.isArray(data?.detail)) {
        detail = data.detail
          .map((item: { loc?: unknown[]; msg?: string }) => {
            const field = Array.isArray(item.loc) ? String(item.loc[item.loc.length - 1] ?? '') : ''
            return field ? `${field}: ${item.msg ?? '格式不正确'}` : String(item.msg ?? '参数校验失败')
          })
          .join('；')
      }
    } catch {
      // 忽略非 JSON 错误体
    }
    throw new ApiError(res.status, detail)
  }
  return (await res.json()) as T
}

/** 生成幂等提交 ID，防止跨设备或弱网重发导致重复复习日志。 */
export function createSubmissionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `sub-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

/** 构造课包静态资源（离线音频/SVG）访问 URL。 */
export function buildPackAssetUrl(packDir: string, assetPath: string): string {
  return `/api/packs/${encodeURIComponent(packDir)}/${assetPath}`
}

/** 构造课包原声按时间轴 [start_ms, end_ms] 截取的片段 URL（真原声跟读波形 AB 对比）。 */
export function buildPackAssetSegmentUrl(
  packDir: string,
  assetPath: string,
  startMs: number,
  endMs: number,
): string {
  const query = new URLSearchParams({
    pack_dir: packDir,
    asset_path: assetPath,
    start_ms: String(Math.max(0, Math.round(startMs))),
    end_ms: String(Math.max(0, Math.round(endMs))),
  })
  return `/api/audio/segment?${query.toString()}`
}

const ACCENT_STORAGE_KEY = 'english_study_tts_accent'
const AUTO_SPEAK_STORAGE_KEY = 'english_study_auto_speak'
const TTS_ENGINE_STORAGE_KEY = 'english_study_tts_engine'
const THEME_STORAGE_KEY = 'english_study_theme'

export type ThemeMode = 'light' | 'sepia' | 'dark'
export type TtsEngineMode = 'auto' | 'fast'

const preferredAccent = ref<'us' | 'uk'>(
  typeof localStorage !== 'undefined' && localStorage.getItem(ACCENT_STORAGE_KEY) === 'uk' ? 'uk' : 'us',
)

const autoSpeakEnabled = ref<boolean>(
  typeof localStorage === 'undefined' || localStorage.getItem(AUTO_SPEAK_STORAGE_KEY) !== '0',
)

const preferredTtsEngine = ref<TtsEngineMode>(
  typeof localStorage !== 'undefined' && localStorage.getItem(TTS_ENGINE_STORAGE_KEY) === 'fast' ? 'fast' : 'auto',
)

function readInitialTheme(): ThemeMode {
  if (typeof localStorage === 'undefined') return 'light'
  const raw = localStorage.getItem(THEME_STORAGE_KEY)
  if (raw === 'sepia' || raw === 'dark' || raw === 'light') return raw
  return 'light'
}

const currentTheme = ref<ThemeMode>(readInitialTheme())
if (typeof document !== 'undefined') {
  document.documentElement.setAttribute('data-theme', currentTheme.value)
}

/** 读取当前界面主题（light 亮白 / sepia 护眼暖纸 / dark 深夜专注）。 */
export function getTheme(): ThemeMode {
  return currentTheme.value
}

/** 切换并持久化全局界面主题。 */
export function setTheme(mode: ThemeMode): void {
  currentTheme.value = mode
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', mode)
  }
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem(THEME_STORAGE_KEY, mode)
  }
}

/** 读取离线语音引擎模式（auto 广播音质优先 / fast Piper 极速响应）。 */
export function getTtsEngine(): TtsEngineMode {
  return preferredTtsEngine.value
}

/** 切换并持久化离线语音引擎模式。 */
export function setTtsEngine(mode: TtsEngineMode): void {
  preferredTtsEngine.value = mode
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem(TTS_ENGINE_STORAGE_KEY, mode)
  }
}

/** 读取当前用户偏好的离线语音口音（us 美音 / uk 英音）。 */
export function getPreferredAccent(): 'us' | 'uk' {
  return preferredAccent.value
}

/** 切换并持久化全局语音口音（us 美音 / uk 英音）。 */
export function setPreferredAccent(accent: 'us' | 'uk'): void {
  preferredAccent.value = accent
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem(ACCENT_STORAGE_KEY, accent)
  }
}

/** 读取全局「自动发音」开关（默认开启；关闭后仅手动点击播放按钮时才发音）。 */
export function getAutoSpeak(): boolean {
  return autoSpeakEnabled.value
}

/** 切换并持久化全局「自动发音」开关状态。 */
export function setAutoSpeak(enabled: boolean): void {
  autoSpeakEnabled.value = enabled
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem(AUTO_SPEAK_STORAGE_KEY, enabled ? '1' : '0')
  }
}

const CJK_PATTERN = /[\u2e80-\u2eff\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef]+/g
const EMPTY_BRACKETS_PATTERN = /\(\s*\)|\[\s*\]|\{\s*\}/g

/** 提取可供英文 TTS 朗读的文本：剔除中文字符与中文标点，纯中文或中文数字元信息行返回空串。 */
export function extractSpeakableEnglish(rawText: string): string {
  let text = (rawText || '').trim()
  if (!text) return ''
  const hasCjk = CJK_PATTERN.test(text)
  CJK_PATTERN.lastIndex = 0
  text = text
    .replace(/℃|°C/g, ' degrees Celsius ')
    .replace(/℉|°F/g, ' degrees Fahrenheit ')
    .replace(/(\d)\s*[–—]\s*(\d)/g, '$1 to $2')
  if (hasCjk) {
    text = text.replace(CJK_PATTERN, ' ').replace(EMPTY_BRACKETS_PATTERN, ' ')
    if (!/[A-Za-z]/.test(text)) return ''
  }
  return text.replace(/\s+/g, ' ').trim()
}

/** 判断句子是否包含可朗读的英文内容。 */
export function hasSpeakableEnglish(rawText: string): boolean {
  return extractSpeakableEnglish(rawText).length > 0
}

/** 构造按需美音/英音离线神经网络合成与缓存 URL。 */
export function buildTtsUrl(text: string, accent?: 'us' | 'uk'): string {
  const act = accent || getPreferredAccent()
  const eng = getTtsEngine()
  const speakable = extractSpeakableEnglish(text)
  const suffix = eng === 'fast' ? '&engine=fast' : ''
  return `/api/tts/speak?text=${encodeURIComponent(speakable || text)}&accent=${act}${suffix}`
}

const prefetchedTtsUrls = new Set<string>()
const prefetchQueue: string[] = []
let prefetchBusy = false

async function drainPrefetchQueue(): Promise<void> {
  if (prefetchBusy) return
  prefetchBusy = true
  while (prefetchQueue.length > 0) {
    const url = prefetchQueue.shift()!
    try {
      await fetch(url, { credentials: 'include' })
    } catch {
      // 后台预热失败时忽略，实际播放时再重试
    }
  }
  prefetchBusy = false
}

/** 后台静默预热指定英文词句的离线 TTS 缓存，使后续点击或连播零等待。 */
export function prefetchTts(text: string, accent?: 'us' | 'uk'): void {
  const speakable = extractSpeakableEnglish(text)
  if (!speakable || speakable.length > 600) return
  const url = buildTtsUrl(speakable, accent)
  if (prefetchedTtsUrls.has(url)) return
  if (prefetchedTtsUrls.size >= 400) prefetchedTtsUrls.clear()
  prefetchedTtsUrls.add(url)
  prefetchQueue.push(url)
  void drainPrefetchQueue()
}

/** 构造 Anki TSV 生词本下载 URL。 */
export function buildVocabExportTsvUrl(profileId: string): string {
  return `/api/vocab/export-tsv?profile_id=${encodeURIComponent(profileId)}`
}

/** 构造网页家长端备份包下载 URL（light=仅个人数据轻量包 / full=含内置课包全量包）。 */
export function buildBackupDownloadUrl(mode: 'light' | 'full' = 'full'): string {
  return `/api/admin/backup?mode=${mode}`
}

/** 构造私密录音受控播放 URL（校验档案归属）。 */
export function buildRecordingAudioUrl(recId: string, profileId: string): string {
  return `/api/recordings/${encodeURIComponent(recId)}/audio?profile_id=${encodeURIComponent(profileId)}`
}

export interface Textbook {
  id: string
  title: string
  revision: string
  stage: string
  favorite: boolean
  trashed: boolean
  folder: string
  audio: boolean
  sentence_count: number
  item_count: number
  done: number
  mode: string
  position: number
  visits: number
  opened_at: string
}

export function libraryUrl(profileId: string, lessonId: string, action = '') {
  return '/api/library/' + encodeURIComponent(lessonId) + action + '?profile_id=' + encodeURIComponent(profileId)
}

export const api = {
  library: (profile: string) => requestJson<Textbook[]>('/api/library?profile_id=' + encodeURIComponent(profile)),
  libraryState: (profile: string, id: string) =>
    requestJson<{ mode: string; position: number }>(libraryUrl(profile, id, '/position')),
  savePosition: (profile: string, id: string, mode: string, position: number, sessionId: string) =>
    requestJson(libraryUrl(profile, id, '/position'), {
      method: 'PUT', keepalive: true, body: JSON.stringify({ mode, position, session_id: sessionId }),
    }),
  organize: (profile: string, id: string, patch: Partial<Pick<Textbook, 'favorite' | 'trashed' | 'folder'>>) =>
    requestJson(libraryUrl(profile, id), { method: 'PATCH', body: JSON.stringify(patch) }),
  editBook: (profile: string, id: string, title: string, revision: string, lines: { text: string; translation: string }[]) =>
    requestJson(libraryUrl(profile, id), { method: 'PUT', body: JSON.stringify({ title, revision, lines }) }),
  importBook: (profile: string, archive: File) => {
    const body = new FormData()
    body.append('archive', archive)
    return requestJson<{ lesson_id: string }>('/api/library/import?profile_id=' + encodeURIComponent(profile), { method: 'POST', body })
  },
  getHealth: () => requestJson<HealthStatus>('/api/health'),

  loginPasscode: (passcode: string) =>
    requestJson<{ authenticated: boolean }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ passcode }),
    }),

  listProfiles: () => requestJson<Profile[]>('/api/profiles'),

  createProfile: (payload: { id: string; name: string; stage: string; allowed_stages?: string[] }) =>
    requestJson<Profile>('/api/profiles', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  verifyProfilePin: (profileId: string, pin: string) =>
    requestJson<{ verified: boolean }>(`/api/profiles/${encodeURIComponent(profileId)}/verify-pin`, {
      method: 'POST',
      body: JSON.stringify({ pin }),
    }),

  updateProfilePin: (profileId: string, currentPin: string, newPin: string) =>
    requestJson<Profile>(`/api/profiles/${encodeURIComponent(profileId)}/pin`, {
      method: 'PUT',
      body: JSON.stringify({ current_pin: currentPin, new_pin: newPin }),
    }),

  getLearningPath: (profileId: string) =>
    requestJson<LearningPathResponse>(
      `/api/learning-path?profile_id=${encodeURIComponent(profileId)}`,
    ),

  listLessons: (profileId: string, module?: string) => {
    const query = new URLSearchParams({ profile_id: profileId })
    if (module) query.set('module', module)
    return requestJson<LessonSummary[]>(`/api/lessons?${query.toString()}`)
  },

  getLessonDetail: (lessonId: string, profileId: string) =>
    requestJson<LessonDetail>(
      `/api/lessons/${encodeURIComponent(lessonId)}?profile_id=${encodeURIComponent(profileId)}`,
    ),

  completeItem: (lessonId: string, itemId: string, profileId: string, answer: Record<string, unknown>, eventKey: string, elapsedMs: number) =>
    requestJson<{ completed: boolean; answer: Record<string, unknown>; completed_at: string; completed_count: number; total_items: number; percent: number }>(
      `/api/lessons/${encodeURIComponent(lessonId)}/items/${encodeURIComponent(itemId)}/complete`,
      {
        method: 'POST',
        body: JSON.stringify({ profile_id: profileId, answer, event_key: eventKey, elapsed_ms: elapsedMs }),
      },
    ),

  listVocab: (profileId: string, dueOnly = false, withPractice = false) =>
    requestJson<VocabCard[]>(
      `/api/vocab?profile_id=${encodeURIComponent(profileId)}&due_only=${dueOnly ? 'true' : 'false'}&with_practice=${withPractice}`,
    ),

  collectVocab: (payload: {
    profile_id: string
    word: string
    phonetic: string
    meaning: string
    lesson_id: string
    item_id: string
    source_sentence: string
  }) =>
    requestJson<{ created: boolean; card: VocabCard }>('/api/vocab', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getFamiliarity: (profileId: string) =>
    requestJson<FamiliaritySets>(`/api/vocab/familiarity?profile_id=${encodeURIComponent(profileId)}`),

  setKnownWord: (payload: { profile_id: string; word: string; known: boolean }) =>
    requestJson<{ word: string; known: boolean }>('/api/vocab/known', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getFsrsPrefs: (profileId: string) =>
    requestJson<{ desired_retention: number; daily_review_limit: number }>(
      `/api/vocab/fsrs-prefs?profile_id=${encodeURIComponent(profileId)}`,
    ),

  setFsrsPrefs: (payload: { profile_id: string; desired_retention: number; daily_review_limit: number }) =>
    requestJson<{ desired_retention: number; daily_review_limit: number }>('/api/vocab/fsrs-prefs', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  collectMissedWords: (payload: {
    profile_id: string
    lesson_id: string
    items: Array<{ word: string; phonetic?: string; meaning?: string; source_sentence?: string }>
  }) =>
    requestJson<{ collected: number; merged: number }>('/api/vocab/missed', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  submitReview: (payload: {
    submission_id: string
    profile_id: string
    vocab_id: number
    rating: 'again' | 'hard' | 'good' | 'easy' | 'forgot' | 'remembered'
  }) =>
    requestJson<{ duplicate: boolean; vocab: VocabCard }>('/api/review/submit', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listRecordings: (profileId: string, lessonId: string, itemId?: string) => {
    const query = new URLSearchParams({ profile_id: profileId, lesson_id: lessonId })
    if (itemId) query.set('item_id', itemId)
    return requestJson<RecordingItem[]>(`/api/recordings?${query.toString()}`)
  },

  uploadRecording: (params: {
    profileId: string
    lessonId: string
    itemId: string
    durationMs: number
    blob: Blob
  }) => {
    const form = new FormData()
    form.append('profile_id', params.profileId)
    form.append('lesson_id', params.lessonId)
    form.append('item_id', params.itemId)
    form.append('duration_ms', String(params.durationMs))
    form.append('audio', params.blob, 'recording')
    return requestJson<RecordingItem>('/api/recordings', {
      method: 'POST',
      body: form,
    })
  },

  deleteRecording: (recId: string, profileId: string) =>
    requestJson<{ deleted: boolean }>(
      `/api/recordings/${encodeURIComponent(recId)}?profile_id=${encodeURIComponent(profileId)}`,
      { method: 'DELETE' },
    ),

  evaluateRecording: (recId: string, profileId: string, expectedText: string) =>
    requestJson<RecordingEvaluation>(`/api/recordings/${encodeURIComponent(recId)}/evaluate`, {
      method: 'POST',
      body: JSON.stringify({ profile_id: profileId, expected_text: expectedText }),
    }),

  lookupDictionary: (word: string) =>
    requestJson<DictionaryLookupResult>(`/api/dictionary/lookup?word=${encodeURIComponent(word)}`),

  getStatsOverview: (profileId: string) =>
    requestJson<StatsOverview>(`/api/stats/overview?profile_id=${encodeURIComponent(profileId)}`),

  importVocabTsv: (profileId: string, tsvText: string) =>
    requestJson<{ imported: number; merged: number }>('/api/vocab/import-tsv', {
      method: 'POST',
      body: JSON.stringify({ profile_id: profileId, tsv_text: tsvText }),
    }),

  createCustomTextPack: (payload: {
    profile_id: string
    title: string
    stage: string
    text: string
  }) =>
    requestJson<{ lesson_id: string; sentence_count: number; keyword_count: number }>(
      '/api/custom-packs/text',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  createCustomAudioPack: (params: {
    profileId: string
    title: string
    stage: string
    srtText: string
    audioFile: File
  }) => {
    const form = new FormData()
    form.append('profile_id', params.profileId)
    form.append('title', params.title)
    form.append('stage', params.stage)
    form.append('srt_text', params.srtText)
    form.append('audio', params.audioFile, params.audioFile.name)
    return requestJson<{
      lesson_id: string
      source_mode: string
      sentence_count: number
      keyword_count: number
    }>('/api/custom-packs/audio', {
      method: 'POST',
      body: form,
    })
  },

  previewEbook: (profileId: string, file: File) => {
    const form = new FormData()
    form.append('profile_id', profileId)
    form.append('file', file, file.name)
    return requestJson<{
      chapters: Array<{ index: number; title: string; char_count: number; preview: string }>
    }>('/api/custom-packs/ebook/preview', {
      method: 'POST',
      body: form,
    })
  },

  importEbookChapter: (params: {
    profileId: string
    title: string
    stage: string
    chapterIndex: number
    file: File
  }) => {
    const form = new FormData()
    form.append('profile_id', params.profileId)
    form.append('title', params.title)
    form.append('stage', params.stage)
    form.append('chapter_index', String(params.chapterIndex))
    form.append('file', params.file, params.file.name)
    return requestJson<{
      lesson_id: string
      source_mode: string
      sentence_count: number
      keyword_count: number
    }>('/api/custom-packs/ebook/import', {
      method: 'POST',
      body: form,
    })
  },

  getAiStatus: () => requestJson<AIStatus>('/api/ai/status'),

  coachWriting: (payload: { essay: string; stage_label: string; model?: string }) =>
    requestJson<{ feedback: string; model: string }>('/api/ai/writing-coach', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getWritingDraft: (profileId: string, promptId: string) =>
    requestJson<{ essay_text: string; updated_at: string }>(
      `/api/writing/draft?profile_id=${encodeURIComponent(profileId)}&prompt_id=${encodeURIComponent(promptId)}`,
    ),

  saveWritingDraft: (payload: { profile_id: string; prompt_id: string; essay_text: string }) =>
    requestJson<{ prompt_id: string; updated_at: string }>('/api/writing/draft', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  listWritingVersions: (profileId: string, promptId: string) =>
    requestJson<Array<{ text: string; at: number; word_count: number; issue_count: number }>>(
      `/api/writing/versions?profile_id=${encodeURIComponent(profileId)}&prompt_id=${encodeURIComponent(promptId)}`,
    ),

  saveWritingVersion: (payload: {
    profile_id: string
    prompt_id: string
    essay_text: string
    word_count: number
    issue_count: number
    saved_at_ms?: number
  }) =>
    requestJson<{ id: number; at: number }>('/api/writing/versions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generatePassageQuiz: (payload: {
    mode: 'vocab' | 'grammar'
    sentences: Array<{ id: string; text: string; translation?: string }>
  }) =>
    requestJson<{
      mode: 'vocab' | 'grammar'
      questions: Array<{
        prompt: string
        answer: string
        lemma: string
        phonetic: string
        meaning: string
        options: string[]
        analysis: string
      } | null>
    }>('/api/quiz/passage', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getCacheStats: () =>
    requestJson<{ file_count: number; total_bytes: number; total_mb: number; max_mb: number }>(
      '/api/admin/cache-stats',
    ),

  clearCache: () =>
    requestJson<{ deleted_files: number; freed_bytes: number }>('/api/admin/cache-clear', {
      method: 'POST',
    }),

  speakingPartner: (payload: {
    topic: string
    user_speech: string
    stage_label: string
    model?: string
  }) =>
    requestJson<{ reply: string; model: string }>('/api/ai/speaking-partner', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
