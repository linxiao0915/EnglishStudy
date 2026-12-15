<script setup lang="ts">
/**
 * 分级绘本故事与四六级/雅思托福限时阅读理解实战组件。
 * 支持考场倒计时、任意词 ECDICT 查词、在学生词琥珀色标记，以及交卷后在原文自动高亮对应出题证据句。
 */
import { computed, onUnmounted, ref } from 'vue'
import type { LessonItem, ReadingQuestion, VocabAnnotation } from '../types/models'
import SentencePlayer from './SentencePlayer.vue'
import TapWordText from './TapWordText.vue'

const props = defineProps<{
  item: LessonItem
  savedWords?: string[]
  knownWords?: string[]
  masteredWords?: string[]
  profileId: string
  savedAnswer?: Record<string, unknown>
  completed: boolean
}>()

const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
  collectVocab: [vocab: VocabAnnotation]
  analyzeSentence: [text: string]
  updated: []
}>()

const saved = props.savedAnswer?.answers as Record<string, string> | undefined
const answers = ref<Record<string, string>>({ ...saved })
const submitted = ref(Boolean(saved))
const activeSentence = ref(-1)
const player = ref<InstanceType<typeof SentencePlayer>>()
const translations = ref(new Set<string>())
const words = computed(() => (props.item.sentences || []).flatMap(s => s.text.toLowerCase().match(/[a-z]+(?:'[a-z]+)?/g) || []))
const inReview = computed(() => {
  const notebook = new Set(props.savedWords?.map(w => w.toLowerCase()))
  return new Set(words.value.filter(w => notebook.has(w))).size
})
const showTranslation = ref(false)
const limit = props.item.time_limit_sec || 480
const remainingSec = ref(Number(props.savedAnswer?.remainingSec ?? limit))
const timerRunning = ref(false)
let timerHandle: ReturnType<typeof setInterval> | null = null

const questions = computed<ReadingQuestion[]>(() => props.item.rc_questions || [])

const evidenceBadgeMap = computed(() => {
  if (!submitted.value) return new Map<string, string[]>()
  const map = new Map<string, string[]>()
  questions.value.forEach((q, idx) => {
    if (q.evidence_sentence_id) {
      const list = map.get(q.evidence_sentence_id) || []
      list.push(`第 ${idx + 1} 题证据句`)
      map.set(q.evidence_sentence_id, list)
    }
  })
  return map
})

const scoreInfo = computed(() => {
  const total = questions.value.length
  const right = questions.value.filter((q) => answers.value[q.id] === q.correct_option).length
  return { right, total }
})

function formatClock(sec: number): string {
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

function toggleTimer(): void {
  if (timerRunning.value) {
    if (timerHandle) clearInterval(timerHandle)
    timerRunning.value = false
    return
  }
  timerRunning.value = true
  const end = Date.now() + remainingSec.value * 1000
  timerHandle = setInterval(() => {
    remainingSec.value = Math.max(0, Math.ceil((end - Date.now()) / 1000))
    if (!remainingSec.value) submitPaper()
  }, 250)
}

function retry(): void {
  answers.value = {}
  remainingSec.value = limit
  submitted.value = false
  translations.value.clear()
  showTranslation.value = false
}

function submitPaper(): void {
  if (submitted.value) return
  submitted.value = true
  if (timerHandle) clearInterval(timerHandle)
  timerRunning.value = false
  emit('complete', {
    remainingSec: remainingSec.value,
    score: scoreInfo.value.right,
    total: scoreInfo.value.total,
    answers: { ...answers.value },
  })
}

onUnmounted(() => {
  if (timerHandle) clearInterval(timerHandle)
})
</script>

<template>
  <div class="rc-wrap">
    <div class="rc-top">
      <p class="prompt">{{ item.prompt }}</p>
      <div class="timer-bar">
        <span class="clock" :class="{ urgent: remainingSec < 60 }">
          ⏱ {{ formatClock(remainingSec) }}
        </span>
        <button type="button" :disabled="submitted" @click="toggleTimer">
          {{ timerRunning ? '暂停计时' : '开启考场计时' }}
        </button>
        <button type="button" @click="showTranslation = !showTranslation">
          {{ showTranslation ? '隐藏全文译文' : '查看全文译文' }}
        </button>
      </div>
    </div>

    <div class="reading-meta">
      {{ words.length }} 词 · {{ item.sentences?.length }} 句 · 生词本命中 {{ inReview }} 词
    </div>
    <SentencePlayer ref="player" :sentences="item.sentences || []" label="朗读整篇课文"
      :storage-key="'reading:' + profileId + ':' + item.id" @active="activeSentence = $event" />

    <div class="passage-card">
      <div
        v-for="(sent, idx) in item.sentences || []"
        :key="sent.id"
        class="sent-item"
        :class="{ evidence: evidenceBadgeMap.has(sent.id), playing: activeSentence === idx }"
      >
        <div class="sent-header">
          <button class="sent-no" type="button" @click="player?.playSentence(idx)">▶ 第 {{ idx + 1 }} 句</button>
          <button v-if="sent.translation && !showTranslation" type="button" class="sent-no"
            @click="translations.has(sent.id) ? translations.delete(sent.id) : translations.add(sent.id)">
            {{ translations.has(sent.id) ? '收起译文' : '译文' }}
          </button>
          <button type="button" class="sent-no" title="拆解本句主干、从句与词法" @click="emit('analyzeSentence', sent.text)">
            🔍 句法精析
          </button>
          <span
            v-for="tag in evidenceBadgeMap.get(sent.id) || []"
            :key="tag"
            class="ev-pill"
          >
            🎯 {{ tag }}
          </span>
        </div>
        <TapWordText
          :text="sent.text"
          :saved-words="savedWords"
          :known-words="knownWords"
          :mastered-words="masteredWords"
          :profile-id="profileId"
          @collect-vocab="(v) => emit('collectVocab', v)"
          @updated="() => emit('updated')"
        />
        <p v-if="showTranslation || translations.has(sent.id)" class="cn-text">{{ sent.translation }}</p>
      </div>
    </div>

    <div class="questions-stack">
      <div v-for="(q, idx) in questions" :key="q.id" class="q-card">
        <div class="q-title">
          <span class="badge">{{ q.category }}</span>
          <strong>{{ idx + 1 }}. {{ q.stem }}</strong>
        </div>
        <div class="opt-grid">
          <button
            v-for="opt in q.options"
            :key="opt.id"
            type="button"
            class="opt-btn" :disabled="submitted"
            :class="{
              chosen: answers[q.id] === opt.id,
              correct: submitted && opt.id === q.correct_option,
              wrong: submitted && answers[q.id] === opt.id && opt.id !== q.correct_option,
            }"
            @click="answers[q.id] = opt.id"
          >
            <strong>{{ opt.id }}.</strong> {{ opt.text }}
          </button>
        </div>
        <div v-if="submitted" class="q-analysis">
          <strong>答案 {{ q.correct_option }}：</strong>{{ q.analysis }}
        </div>
      </div>
    </div>

    <div class="submit-bar">
      <button v-if="submitted" type="button" @click="retry">重新练习</button>
      <button v-else type="button" class="primary" @click="submitPaper">
        交卷核对并高亮原文证据句
      </button>
      <span v-if="submitted" class="score-text">
        本次得分：<strong>{{ scoreInfo.right }} / {{ scoreInfo.total }}</strong>（上方原文已用绿色框标出每道题的出题证据句）
      </span>
    </div>
  </div>
</template>

<style scoped>
.rc-wrap { display: flex; flex-direction: column; gap: 14px; }
.rc-top { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }
.prompt { margin: 0; font-weight: 600; flex: 1; min-width: 240px; }
.timer-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.clock { font-family: ui-monospace, monospace; font-weight: 800; font-size: 16px; padding: 4px 10px; background: var(--surface-subtle); color: var(--text); border: 1px solid var(--border); border-radius: 8px; }
.clock.urgent { background: var(--danger-soft); color: var(--danger); }
.passage-card { background: var(--surface-subtle); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; display: flex; flex-direction: column; gap: 14px; }
.sent-item { padding: 8px 10px; border-radius: 8px; border-left: 3px solid transparent; }
.sent-item.evidence { background: var(--success-soft); border-left-color: var(--success); }
.sent-item.playing { box-shadow: inset 0 0 0 2px var(--primary); background: var(--primary-soft); }
.opt-btn:disabled { opacity: 1; }
.reading-meta { color: var(--muted); font-size: 14px; }
.sent-header { flex-wrap: wrap; display: flex; align-items: center; gap: 8px; margin-bottom: 2px; }
.sent-no { font-size: 12px; color: var(--muted); font-weight: 700; }
.ev-pill { background: var(--positive-fill); color:var(--on-action); font-size: 11.5px; font-weight: 700; padding: 1px 8px; border-radius: 999px; }
.cn-text { margin: 4px 0 0; font-size: 13.5px; color: var(--muted); }
.questions-stack { display: flex; flex-direction: column; gap: 12px; }
.q-card { border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; background: var(--surface); display: flex; flex-direction: column; gap: 8px; }
.q-title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; color: var(--text); }
.opt-grid { display: flex; flex-direction: column; gap: 6px; }
.opt-btn { text-align: left; padding: 9px 12px; background: var(--surface-subtle); color: var(--text); }
.opt-btn.chosen { border-color: var(--primary); background: var(--primary-soft); color: var(--primary-ink); }
.opt-btn.correct { border-color: var(--success); background: var(--success-soft); color: var(--success); font-weight: 700; }
.opt-btn.wrong { border-color: var(--danger); background: var(--danger-soft); color: var(--danger); }
.q-analysis { font-size: 13.5px; color: var(--primary-ink); background: var(--primary-soft); padding: 10px 12px; border-radius: 8px; }
.submit-bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.score-text { color: var(--success); }
</style>
