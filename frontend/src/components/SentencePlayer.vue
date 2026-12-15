<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  buildTtsUrl,
  extractSpeakableEnglish,
  getPreferredAccent,
  hasSpeakableEnglish,
  prefetchTts,
} from '../api/client'
import type { PassageSentence } from '../types/models'

const props = defineProps<{
  sentences: PassageSentence[]
  source?: string
  storageKey?: string
  label?: string
  initialPosition?: number
}>()
const emit = defineEmits<{ active: [index: number] }>()
const audio = ref<HTMLAudioElement>()
const index = ref(0)
const running = ref(false)
const paused = ref(false)
const error = ref('')
const notice = ref('')
const rate = ref(1)
const mode = ref<'all' | 'single' | 'loop' | 'shadow'>('all')
const timed = computed(() => Boolean(props.source && props.sentences.length && props.sentences.every(
  s => s.start_ms != null && s.end_ms != null && s.end_ms > s.start_ms,
)))
let timer: number | undefined
let idlePrefetchTimer: number | undefined
let sequence = 0
let chunks: string[] = []
let part = 0
let single = false

function findSpeakableIndex(from: number, step: 1 | -1): number {
  if (timed.value) {
    return props.sentences[from] ? from : -1
  }
  for (let cur = from; cur >= 0 && cur < props.sentences.length; cur += step) {
    if (hasSpeakableEnglish(props.sentences[cur].text)) return cur
  }
  return -1
}

const prevIndex = computed(() => findSpeakableIndex(index.value - 1, -1))
const nextIndex = computed(() => findSpeakableIndex(index.value + 1, 1))

// 句子是播放单位：先清洗剔除中文字符，再将个别无标点长句按词切片，每段均低于服务端 650 字符上限。
function splitText(text: string): string[] {
  const result: string[] = []
  let rest = (timed.value ? text : extractSpeakableEnglish(text)).trim()
  while (rest.length > 600) {
    const space = rest.lastIndexOf(' ', 600)
    const cut = space > 0 ? space : /[\uD800-\uDBFF]/.test(rest[599]) ? 599 : 600
    result.push(rest.slice(0, cut))
    rest = rest.slice(cut).trim()
  }
  if (rest) result.push(rest)
  return result
}

function prefetchUpcoming(fromIdx: number, count = 2): void {
  if (timed.value || !props.sentences.length) return
  let cur = fromIdx
  let queued = 0
  while (cur >= 0 && cur < props.sentences.length && queued < count) {
    const found = findSpeakableIndex(cur, 1)
    if (found < 0) break
    const firstChunk = splitText(props.sentences[found].text)[0]
    if (firstChunk) {
      prefetchTts(firstChunk)
      queued++
    }
    cur = found + 1
  }
}

function stop(): void {
  sequence++
  shadowing.value = false
  window.clearTimeout(timer)
  audio.value?.pause()
  running.value = false
  paused.value = false
  emit('active', -1)
}

function remember(i: number): void {
  index.value = i
  if (props.storageKey) {
    try { localStorage.setItem(props.storageKey, String(i)) } catch { /* 禁用本地存储时继续播放 */ }
  }
}

function fail(): void {
  stop()
  error.value = '此句播放失败，请检查音频、字幕时间或本地语音服务后重试。'
}

function advance(): void {
  const el = audio.value
  if (!running.value || !el) return
  window.clearTimeout(timer)
  el.pause()
  if (!timed.value && ++part < chunks.length) {
    void playPart()
    return
  }
  const i = index.value
  const upcoming = findSpeakableIndex(i + 1, 1)
  if (mode.value === 'loop') {
    start(i, single)
  } else if (mode.value === 'shadow') {
    const sentence = props.sentences[i]
    const cleanWords = extractSpeakableEnglish(sentence.text).split(/\s+/).filter(Boolean).length
    const gap = timed.value ? sentence.end_ms! - sentence.start_ms! : Math.max(1500, cleanWords * 460)
    running.value = false
    shadowing.value = true
    timer = window.setTimeout(() => {
      shadowing.value = false
      if (!single && upcoming >= 0) start(upcoming)
      else stop()
    }, gap / rate.value)
  } else if (!single && mode.value === 'all' && upcoming >= 0) {
    start(upcoming)
  } else {
    stop()
    if (!single && mode.value === 'all') {
      const first = findSpeakableIndex(0, 1)
      remember(first >= 0 ? first : 0)
    }
  }
}

const shadowing = ref(false)
function checkEnd(): void {
  const el = audio.value
  if (!running.value || !timed.value || !el) return
  const remaining = props.sentences[index.value].end_ms! - el.currentTime * 1000
  if (remaining <= 10) advance()
  else timer = window.setTimeout(checkEnd, Math.min(100, remaining / rate.value))
}

async function playPart(resume = false): Promise<void> {
  const el = audio.value
  if (!el) return
  const token = ++sequence
  running.value = true
  paused.value = false
  emit('active', index.value)
  try {
    if (!resume) {
      const url = timed.value ? props.source! : buildTtsUrl(chunks[part])
      if (el.getAttribute('src') !== url || el.error) el.src = url
      el.currentTime = timed.value ? props.sentences[index.value].start_ms! / 1000 : 0
    }
    el.playbackRate = rate.value
    await el.play()
    if (token !== sequence) return
    if (timed.value) {
      if (Number.isFinite(el.duration) && props.sentences[index.value].start_ms! >= el.duration * 1000) return fail()
      checkEnd()
    } else {
      if (chunks[part + 1]) prefetchTts(chunks[part + 1])
      if (!single && (mode.value === 'all' || mode.value === 'shadow')) {
        prefetchUpcoming(index.value + 1, 2)
      }
    }
  } catch {
    if (token === sequence) fail()
  }
}

function start(i: number, one = false): void {
  if (!props.sentences[i]) return
  stop()
  shadowing.value = false
  error.value = ''
  notice.value = ''
  let targetIdx = i
  if (!timed.value && !hasSpeakableEnglish(props.sentences[targetIdx].text)) {
    if (one) {
      remember(targetIdx)
      notice.value = '该行不含英文内容，已跳过英文朗读。'
      return
    }
    const nextSpeakable = findSpeakableIndex(targetIdx + 1, 1)
    if (nextSpeakable < 0) {
      notice.value = '后续没有可朗读的英文句子。'
      return
    }
    targetIdx = nextSpeakable
  }
  single = one
  remember(targetIdx)
  part = 0
  chunks = splitText(props.sentences[targetIdx].text)
  if (!timed.value && !chunks.length) return
  void playPart()
}

function toggle(): void {
  if (shadowing.value) {
    stop()
    shadowing.value = false
  } else if (running.value) {
    stop()
    paused.value = true
  } else if (paused.value) void playPart(true)
  else start(index.value)
}

watch(rate, value => { if (audio.value) audio.value.playbackRate = value })
watch([() => props.storageKey, () => props.sentences[0]?.id, () => props.sentences.length, getPreferredAccent], () => {
  stop()
  shadowing.value = false
  error.value = ''
  notice.value = ''
  index.value = 0
  if (props.storageKey) {
    try {
      const saved = Number(localStorage.getItem(props.storageKey))
      if (props.sentences[saved]) index.value = saved
    } catch { /* 本地存储不可用 */ }
  }
  if (props.initialPosition != null && props.sentences[props.initialPosition]) index.value = props.initialPosition
  window.clearTimeout(idlePrefetchTimer)
  idlePrefetchTimer = window.setTimeout(() => prefetchUpcoming(index.value, 1), 250)
}, { immediate: true })
onBeforeUnmount(() => {
  window.clearTimeout(idlePrefetchTimer)
  stop()
})
function seek(i: number): void {
  if (!props.sentences[i] || i === index.value) return
  stop()
  notice.value = ''
  remember(i)
  window.clearTimeout(idlePrefetchTimer)
  idlePrefetchTimer = window.setTimeout(() => prefetchUpcoming(i, 1), 250)
}
defineExpose({ playSentence: (i: number) => start(i, true), stop, seek })
</script>

<template>
  <div v-if="sentences.length" class="sentence-player">
    <audio ref="audio" preload="none" @ended="advance" />
    <button type="button" class="primary" @click="toggle">
      {{ shadowing ? '跟读中 · 停止' : running ? '暂停' : paused ? '继续' : label || (timed ? '播放原声' : '朗读全文') }}
    </button>
    <template v-if="sentences.length > 1">
      <button type="button" :disabled="prevIndex < 0" @click="start(prevIndex)">上一句</button>
      <span>{{ index + 1 }} / {{ sentences.length }}</span>
      <button type="button" :disabled="nextIndex < 0" @click="start(nextIndex)">下一句</button>
      <button v-if="index" type="button" @click="start(0)">从头播放</button>
    </template>
    <select v-model="mode" aria-label="播放模式">
      <option value="all">顺序播放</option>
      <option value="single">单句播放</option>
      <option value="loop">单句循环</option>
      <option value="shadow">留白跟读</option>
    </select>
    <select v-model.number="rate" aria-label="播放速度">
      <option v-for="r in [0.6, 0.75, 1, 1.2, 1.5]" :key="r" :value="r">{{ r }}×</option>
    </select>
    <span v-if="notice" class="skip-hint">{{ notice }}</span>
    <span v-if="error" role="alert">{{ error }}</span>
  </div>
</template>

<style scoped>
.sentence-player { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-variant-numeric: tabular-nums; }
select { padding: 8px; border-radius: 8px; background: var(--surface); border: 1px solid var(--border); font: inherit; color: var(--text); }
.skip-hint { color: var(--muted); font-size: 13px; }
[role=alert] { color: var(--danger); }
</style>
