<script setup lang="ts">
/**
 * Anki FSRS 三模式主动召回复习中心 + Anki TSV 双向导通视图。
 * 模式 1：经典闪卡（带正面真人离线发音）
 * 模式 2：看中文释义默写英文（根据拼写对错自动高亮推荐 FSRS 档位，消灭假性眼熟记忆）
 * 模式 3：纯听音辨词默写（遮盖词形与释义，听离线语音拼写单词）
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api, buildTtsUrl, buildVocabExportTsvUrl, createSubmissionId, getAutoSpeak, prefetchTts } from '../api/client'
import type { VocabCard } from '../types/models'
import FsrsPrefsBar from '../components/FsrsPrefsBar.vue'
import MistakeNotebook from '../components/MistakeNotebook.vue'

const props = defineProps<{
  profileId: string
}>()

const emit = defineEmits<{
  updated: []
  retry: [lessonId: string, itemId: string]
}>()

type FsrsRating = 'again' | 'hard' | 'good' | 'easy'
type ReviewMode = 'flashcard' | 'meaning_spell' | 'listen_spell'

const RATING_LABELS: Record<FsrsRating, string> = {
  again: '忘了 (Again)',
  hard: '模糊 (Hard)',
  good: '记得 (Good)',
  easy: '轻松 (Easy)',
}

const reviewMode = ref<ReviewMode>('flashcard')
const dueCards = ref<VocabCard[]>([])
const allCards = ref<VocabCard[]>([])
const showAnswer = ref(false)
const spellInput = ref('')
const spellChecked = ref(false)
const spellMatched = ref(false)
const recommendedRating = ref<FsrsRating | null>(null)
const submitting = ref(false)
const message = ref('')
const currentSubmissionId = ref(createSubmissionId())

const showImportBox = ref(false)
const tsvImportText = ref('')
const showPrefs = ref(false)
let ttsAudio: HTMLAudioElement | null = null

type Deck = 'due' | 'today' | 'hard'
const deck = ref<Deck>('due')
const practiceQueue = ref<VocabCard[]>([])
const today = computed(() => allCards.value.filter(c => c.today_misses))
const hard = computed(() => allCards.value.filter(c => c.hard_count)
  .sort((a, b) => (b.hard_count ?? 0) - (a.hard_count ?? 0)))
const currentCard = computed(() => (deck.value === 'due' ? dueCards : practiceQueue).value[0] ?? null)
const nextDue = computed(() => allCards.value.reduce(
  (earliest, c) => Math.min(earliest, Date.parse(c.next_review_at)), Infinity,
))
let refreshTimer: ReturnType<typeof setTimeout> | undefined
let requestId = 0
const error = ref('')

function interval(seconds: number): string {
  if (seconds >= 86400) return `${Math.round(seconds / 86400)} 天`
  const minutes = Math.floor(seconds / 60)
  return (minutes ? `${minutes} 分` : '') + (seconds % 60 ? `${seconds % 60} 秒` : '钟')
}

function dueTime(at: number): string {
  return new Date(at).toLocaleString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

function selectDeck(value: Deck): void {
  deck.value = value
  practiceQueue.value = value === 'due' ? [] : [...(value === 'today' ? today.value : hard.value)]
  message.value = ''
  resetCardState()
}

function practiceAgain(repeat: boolean): void {
  const card = practiceQueue.value.shift()
  if (repeat && card) practiceQueue.value.push(card)
  resetCardState()
}

function speakWord(word: string): void {
  if (!word) return
  if (ttsAudio) ttsAudio.pause()
  ttsAudio = new Audio(buildTtsUrl(word))
  ttsAudio.play().catch(() => {
    // 忽略浏览器自动播放策略限制
  })
}

async function loadData(): Promise<void> {
  const id = ++requestId
  clearTimeout(refreshTimer)
  error.value = ''
  try {
    const [due, all] = await Promise.all([
      api.listVocab(props.profileId, true),
      api.listVocab(props.profileId, false, true),
    ])
    if (id !== requestId) return
    dueCards.value = due
    allCards.value = all
    if (deck.value === 'due') resetCardState()
    // 时间到后自动接回短间隔卡，专项加练不受刷新影响。
    if (!due.length && Number.isFinite(nextDue.value)) {
      const delay = Math.max(1000, Math.min(86400000, nextDue.value - Date.now() + 250))
      refreshTimer = setTimeout(async () => {
        await loadData()
        if (dueCards.value.length) emit('updated')
      }, delay)
    }
  } catch (err) {
    if (id === requestId) error.value = err instanceof Error ? err.message : '复习队列加载失败'
  }
}

function resetCardState(): void {
  showAnswer.value = false
  spellInput.value = ''
  spellChecked.value = false
  spellMatched.value = false
  recommendedRating.value = null
  currentSubmissionId.value = createSubmissionId()
}

function revealFlashcard(): void {
  showAnswer.value = true
  if (currentCard.value && getAutoSpeak()) {
    speakWord(currentCard.value.word)
  }
}

function checkActiveSpelling(): void {
  if (!currentCard.value) return
  const expected = currentCard.value.word.trim().toLowerCase()
  const actual = spellInput.value.trim().toLowerCase()
  spellChecked.value = true
  spellMatched.value = actual === expected
  recommendedRating.value = spellMatched.value ? 'good' : 'again'
  showAnswer.value = true
  if (getAutoSpeak()) {
    speakWord(currentCard.value.word)
  }
}

watch([currentCard, reviewMode], ([card, mode]) => {
  if (!card) return
  prefetchTts(card.word)
  const list = deck.value === 'due' ? dueCards.value : practiceQueue.value
  if (list[1]?.word) prefetchTts(list[1].word)
  if (getAutoSpeak() && (mode === 'flashcard' || mode === 'listen_spell')) {
    speakWord(card.word)
  }
})

async function submit(rating: FsrsRating): Promise<void> {
  const card = currentCard.value
  if (!card || submitting.value || deck.value !== 'due') return
  const profile = props.profileId
  submitting.value = true
  try {
    const res = await api.submitReview({
      submission_id: currentSubmissionId.value,
      profile_id: props.profileId,
      vocab_id: card.id,
      rating,
    })
    if (props.profileId !== profile) return
    message.value = `「${card.word}」已标记为${RATING_LABELS[rating]}，下次复习时间 ${dueTime(Date.parse(res.vocab.next_review_at))}`
    dueCards.value = []
    await loadData()
    emit('updated')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '复习提交失败，请重试'
  } finally {
    submitting.value = false
  }
}

async function runImportTsv(): Promise<void> {
  if (!tsvImportText.value.trim()) return
  const res = await api.importVocabTsv(props.profileId, tsvImportText.value)
  message.value = `成功导入 ${res.imported} 个新词，合并 ${res.merged} 个已有词！`
  tsvImportText.value = ''
  showImportBox.value = false
  await loadData()
  emit('updated')
}

function onReviewKeydown(ev: KeyboardEvent): void {
  const tag = (ev.target as HTMLElement | null)?.tagName || ''
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || ev.ctrlKey || ev.metaKey || ev.altKey) return
  const card = currentCard.value
  if (!card) return
  if (ev.key === 'r' || ev.key === 'R') {
    ev.preventDefault()
    speakWord(card.word)
    return
  }
  if (ev.key === ' ' && reviewMode.value === 'flashcard' && !showAnswer.value) {
    ev.preventDefault()
    revealFlashcard()
    return
  }
  if (showAnswer.value && deck.value === 'due' && !submitting.value) {
    const map: Record<string, FsrsRating> = { '1': 'again', '2': 'hard', '3': 'good', '4': 'easy' }
    if (map[ev.key]) {
      ev.preventDefault()
      void submit(map[ev.key])
    }
  } else if (showAnswer.value && deck.value !== 'due') {
    if (ev.key === '1') {
      ev.preventDefault()
      practiceAgain(true)
    } else if (ev.key === '2' || ev.key === 'Enter' || ev.key === ' ') {
      ev.preventDefault()
      practiceAgain(false)
    }
  }
}

onMounted(() => {
  loadData()
  window.addEventListener('keydown', onReviewKeydown)
})
watch(() => props.profileId, () => {
  ttsAudio?.pause()
  dueCards.value = []
  allCards.value = []
  tsvImportText.value = ''
  selectDeck('due')
  loadData()
})
onUnmounted(() => {
  requestId++
  clearTimeout(refreshTimer)
  ttsAudio?.pause()
  window.removeEventListener('keydown', onReviewKeydown)
})
watch(reviewMode, resetCardState)
</script>

<template>
  <div class="review-page">
    <section class="card">
      <div class="header-row">
        <h3>到期复习队列（待复习 {{ dueCards.length }} 词）</h3>
        <div class="tool-group">
          <span class="algo-badge">Anki FSRS 抗遗忘引擎</span>
          <a :href="buildVocabExportTsvUrl(profileId)" class="btn-link" download>
            📥 导出 Anki (.tsv)
          </a>
          <button type="button" @click="showImportBox = !showImportBox">
            📤 批量导入词表
          </button>
          <button type="button" @click="showPrefs = !showPrefs">
            ⚙ 复习设置
          </button>
        </div>
      </div>

      <FsrsPrefsBar v-if="showPrefs" :profile-id="profileId" />

      <div v-if="showImportBox" class="import-panel">
        <textarea
          v-model="tsvImportText"
          rows="4"
          placeholder="每行格式：单词[Tab或逗号]音标[Tab或逗号]中文释义（可直接粘贴 Anki 导出的 TSV 文本）"
        />
        <button type="button" class="primary" @click="runImportTsv">确认导入到本档案</button>
      </div>

      <div class="mode-tabs" role="group" aria-label="复习范围">
        <button type="button" :disabled="submitting" :class="{ primary: deck === 'due' }" @click="selectDeck('due')">到期复习 · {{ dueCards.length }}</button>
        <button type="button" :disabled="submitting" :class="{ primary: deck === 'today' }" @click="selectDeck('today')">今日错词 · {{ today.length }}</button>
        <button type="button" :disabled="submitting" :class="{ primary: deck === 'hard' }" @click="selectDeck('hard')">困难词 · {{ hard.length }}</button>
      </div>
      <p v-if="deck !== 'due'" class="clue-label">
        {{ deck === 'today' ? '今天忘记或跟打出错的生词' : '曾经忘记、模糊或跟打出错的生词，按次数排序' }}
        · 还剩 {{ practiceQueue.length }} 词 · 加练不改变 FSRS 排期
      </p>
      <div class="mode-tabs">
        <button type="button" :class="{ primary: reviewMode === 'flashcard' }" @click="reviewMode = 'flashcard'">
          ① 经典闪卡自评
        </button>
        <button type="button" :class="{ primary: reviewMode === 'meaning_spell' }" @click="reviewMode = 'meaning_spell'">
          ② 看中文释义默写
        </button>
        <button type="button" :class="{ primary: reviewMode === 'listen_spell' }" @click="reviewMode = 'listen_spell'">
          ③ 纯听音辨词默写
        </button>
        <span class="kbd-hint">快捷键：Space 翻面 · 1-4 评分 · R 重播发音</span>
      </div>

      <p v-if="message" class="ok-msg">{{ message }}</p>

      <p v-if="error" class="err-msg">{{ error }} <button type="button" @click="loadData">刷新队列</button></p>
      <div v-if="!currentCard && deck !== 'due'" class="empty">
        <template v-if="deck === 'today' ? today.length : hard.length">
          本轮加练已完成。<button type="button" @click="selectDeck(deck)">再练一轮</button>
        </template>
        <template v-else>暂无需要加练的生词。</template>
      </div>
      <div v-else-if="!currentCard && Number.isFinite(nextDue)" class="empty">
        当前没有到期生词。下次复习时间 {{ dueTime(nextDue) }}，到时将自动刷新。
      </div>
      <div v-else-if="!currentCard" class="empty">
        当前没有到期生词。可在词书、阅读理解或三阶精听中点击任意生词加入复习队列。
      </div>

      <div v-else class="flashcard">
        <!-- 模式 1：经典闪卡正面 -->
        <div v-if="reviewMode === 'flashcard'" class="word-title">
          {{ currentCard.word }}
          <span class="phonetic">{{ currentCard.phonetic }}</span>
          <button type="button" class="play-btn" @click="speakWord(currentCard.word)">▶ 发音</button>
        </div>

        <!-- 模式 2：看义默写正面 -->
        <div v-else-if="reviewMode === 'meaning_spell'" class="spell-prompt">
          <div class="clue-label">请根据下方释义默写英文单词：</div>
          <div class="clue-meaning">{{ currentCard.sources[0]?.meaning || '（请回想拼写）' }}</div>
        </div>

        <!-- 模式 3：纯听音默写正面 -->
        <div v-else class="spell-prompt">
          <div class="clue-label">点击播放离线语音，听音默写该单词：</div>
          <button type="button" class="primary" @click="speakWord(currentCard.word)">
            🔊 播放单词发音
          </button>
        </div>

        <!-- 主动拼写输入框（模式 2 / 3） -->
        <div v-if="reviewMode !== 'flashcard' && !showAnswer" class="spell-row">
          <input
            v-model="spellInput"
            type="text"
            placeholder="输入英文单词并按回车核对..."
            autocomplete="off"
            spellcheck="false"
            @keyup.enter="checkActiveSpelling"
          />
          <button type="button" class="primary" @click="checkActiveSpelling">核对默写</button>
        </div>

        <button
          v-if="reviewMode === 'flashcard' && !showAnswer"
          type="button"
          class="primary"
          @click="revealFlashcard"
        >
          查看释义与来源句
        </button>

        <!-- 揭晓答案与 FSRS 四档评分 -->
        <template v-if="showAnswer">
          <div v-if="spellChecked" :class="spellMatched ? 'ok-msg' : 'err-msg'">
            {{ spellMatched ? `默写完全正确：${currentCard.word}` : `默写有误（你填：${spellInput || '空'}）→ 正确拼写：${currentCard.word}` }}
          </div>

          <div v-if="reviewMode !== 'flashcard'" class="word-title">
            {{ currentCard.word }}
            <span class="phonetic">{{ currentCard.phonetic }}</span>
            <button type="button" class="play-btn" @click="speakWord(currentCard.word)">▶ 发音</button>
          </div>

          <div class="source-list">
            <div v-for="(src, i) in currentCard.sources" :key="i" class="source-item">
              <div><strong>释义：</strong>{{ src.meaning }}</div>
              <div v-if="src.source_sentence" class="sentence">语境句：{{ src.source_sentence }}</div>
              <div class="meta">来源：{{ src.lesson_id }}</div>
            </div>
          </div>

          <div v-if="deck !== 'due'" class="rating-bar">
            <button type="button" @click="practiceAgain(true)">稍后再练</button>
            <button type="button" class="primary" @click="practiceAgain(false)">已掌握，下一词</button>
          </div>
          <div v-else class="rating-bar">
            <button
              type="button"
              class="danger"
              :class="{ rec: recommendedRating === 'again' }"
              :disabled="submitting"
              @click="submit('again')"
            >
              1. 忘了（Again）<small v-if="currentCard.preview_seconds">{{ interval(currentCard.preview_seconds.again) }}</small>{{ recommendedRating === 'again' ? '★推荐' : '' }}
            </button>
            <button type="button" class="warn" :disabled="submitting" @click="submit('hard')">
              2. 模糊（Hard）<small v-if="currentCard.preview_seconds">{{ interval(currentCard.preview_seconds.hard) }}</small>
            </button>
            <button
              type="button"
              class="primary"
              :class="{ rec: recommendedRating === 'good' }"
              :disabled="submitting"
              @click="submit('good')"
            >
              3. 记得（Good）<small v-if="currentCard.preview_seconds">{{ interval(currentCard.preview_seconds.good) }}</small>{{ recommendedRating === 'good' ? '★推荐' : '' }}
            </button>
            <button type="button" class="success" :disabled="submitting" @click="submit('easy')">
              4. 轻松（Easy）<small v-if="currentCard.preview_seconds">{{ interval(currentCard.preview_seconds.easy) }}</small>
            </button>
          </div>
        </template>
      </div>
    </section>

    <MistakeNotebook :profile-id="profileId" @retry="(lid, iid) => emit('retry', lid, iid)" />

    <details class="card">
      <summary>本档案全部生词（共 {{ allCards.length }} 词）</summary>
      <div v-if="allCards.length === 0" class="empty">暂无生词记录。</div>
      <div v-else class="vocab-list">
        <div v-for="card in allCards" :key="card.id" class="vocab-row">
          <div class="row-top">
            <div>
              <strong>{{ card.word }}</strong>
              <span class="phonetic">{{ card.phonetic }}</span>
              <span class="badge">下次复习 {{ dueTime(Date.parse(card.next_review_at)) }}</span>
            </div>
            <button type="button" class="play-btn" @click="speakWord(card.word)">▶</button>
          </div>
          <div v-for="(src, i) in card.sources" :key="i" class="sub-line">
            • {{ src.meaning }} <span v-if="src.source_sentence">（{{ src.source_sentence }}）</span>
          </div>
        </div>
      </div>
    </details>
  </div>
</template>

<style scoped>
.review-page { display: flex; flex-direction: column; gap: 16px; }
h3 { margin: 0; }
.header-row, .row-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.tool-group, .mode-tabs, .rating-bar, .spell-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.mode-tabs { margin: 12px 0; }
.algo-badge { background: var(--primary-soft); color: var(--primary-ink); font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px; }
.btn-link { text-decoration: none; padding: 6px 12px; border: 1px solid var(--border); border-radius: 8px; color: inherit; font-size: 13.5px; background: var(--surface-subtle); }
.import-panel { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.import-panel textarea, .spell-row input { padding: 8px 10px; border-radius: 8px; border: 1px solid var(--border); font: inherit; }
.prefs-panel {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}
.prefs-panel label { display: flex; align-items: center; gap: 6px; font-size: 13.5px; }
.prefs-panel input { width: 5em; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--border); font: inherit; }
.spell-row input { flex: 1; min-width: 220px; }
.flashcard { display: flex; flex-direction: column; gap: 12px; padding: 16px; border-radius: 10px; background: var(--surface-subtle); }
.word-title { font-size: 26px; font-weight: 700; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.phonetic { font-size: 15px; font-weight: 400; color: var(--muted); }
.play-btn { padding: 3px 10px; font-size: 13px; }
.clue-label { font-size: 13px; color: var(--muted); }
.clue-meaning { font-size: 19px; font-weight: 700; color: var(--primary-ink); margin-top: 4px; }
.source-list { display: flex; flex-direction: column; gap: 8px; }
.source-item { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 10px; }
.sentence, .meta { font-size: 13px; color: var(--muted); }
.rating-bar small { display: block; margin-top: 3px; }
button.warn { background: var(--warning-fill); color:var(--on-action); border-color: var(--warning-fill); }
button.success { background: var(--positive-fill); color:var(--on-action); border-color: var(--positive-fill); }
button.rec { box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.28); }
.vocab-list { display: flex; flex-direction: column; gap: 10px; margin-top: 10px; }
.vocab-row { padding-bottom: 10px; border-bottom: 1px solid var(--border); }
.sub-line { font-size: 14px; color: var(--muted); margin-top: 4px; }
.ok-msg { color: var(--success); font-weight: 600; }
.err-msg { color: var(--danger); font-weight: 600; }
.kbd-hint { font-size: 12px; color: var(--muted); margin-left: auto; }
.empty { color: var(--muted); }
</style>
