<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { buildTtsUrl, getAutoSpeak, prefetchTts } from '../api/client'
import type { LessonDetail, LessonItem, VocabAnnotation } from '../types/models'
import VocabDrill from './VocabDrill.vue'
import QwertyTypingBox from './QwertyTypingBox.vue'
import { annotation, examples } from './vocabulary'

const props = defineProps<{ profileId: string; detail: LessonDetail; savedWords: string[] }>()
const emit = defineEmits<{
  complete: [item: LessonItem, answer: Record<string, unknown>]
  collectVocab: [item: LessonItem, vocab: VocabAnnotation]
}>()
type Mode = 'list' | 'word' | 'sentence'
const mode = ref<Mode>('list')
const cards = computed(() => props.detail.lesson.items)
const sentences = computed(() => cards.value.filter(i => examples(i).some(([en]) => en.trim().split(/\s+/).length >= 3)))
const key = 'english-study:session:' + props.profileId + ':' + props.detail.lesson.id
const autoKey = 'english-study:auto-review:' + props.profileId
const autoCollect = ref((localStorage.getItem(autoKey) ?? localStorage.getItem(key + ':auto')) === 'yes')
const hide = ref(false)
const missed = ref<string[]>([])
const round = ref<string[]>([])
const queue = computed(() => {
  const items = mode.value === 'sentence' ? sentences.value : cards.value
  return round.value.length ? items.filter(i => round.value.includes(i.id)) : items
})
const index = ref(0)
const item = computed(() => queue.value[index.value])
const sample = computed(() => item.value && examples(item.value).find(([en]) => en.trim().split(/\s+/).length >= 3))
let audio: HTMLAudioElement | undefined
let timer: ReturnType<typeof setTimeout> | undefined
const pending = ref(false)
function stop() {
  clearTimeout(timer)
  pending.value = false
  audio?.pause()
}
onUnmounted(stop)
watch(autoCollect, value => localStorage.setItem(autoKey, value ? 'yes' : 'no'))
function speakCurrentAutomatically() {
  if (!getAutoSpeak() || mode.value === 'list') return
  const text = mode.value === 'sentence' ? sample.value?.[0] : item.value?.word
  if (!text) return
  audio?.pause()
  audio = new Audio(buildTtsUrl(text))
  audio.play().catch(() => { playbackError.value = true })
}
function prefetchNeighbors(n: number) {
  const cur = queue.value[n]
  const nxt = queue.value[n + 1]
  if (cur?.word) prefetchTts(cur.word)
  if (nxt?.word) prefetchTts(nxt.word)
  if (mode.value === 'sentence') {
    const curEx = cur && examples(cur).find(([en]) => en.trim().split(/\s+/).length >= 3)
    const nxtEx = nxt && examples(nxt).find(([en]) => en.trim().split(/\s+/).length >= 3)
    if (curEx) prefetchTts(curEx[0])
    if (nxtEx) prefetchTts(nxtEx[0])
  }
}
function move(n: number, automatic = false) {
  if (automatic) pending.value = false
  else stop()
  index.value = n
  if (!round.value.length && mode.value !== 'list') {
    if (item.value) localStorage.setItem(key + ':' + mode.value, item.value.id)
    else localStorage.removeItem(key + ':' + mode.value)
  }
  if (mode.value !== 'list' && item.value) {
    prefetchNeighbors(n)
    speakCurrentAutomatically()
  }
}
function start(next: Mode, retry = false) {
  playbackError.value = false
  mode.value = next
  round.value = retry ? [...missed.value] : []
  missed.value = []
  const last = localStorage.getItem(key + ':' + next)
  const resumed = queue.value.findIndex(i => i.id === last)
  const unfinished = queue.value.findIndex(i => !props.detail.completions[i.id])
  move(retry ? 0 : resumed >= 0 ? resumed : next === 'word' ? Math.max(0, unfinished) : 0)
}
function play() {
  if (!sample.value) return
  audio?.pause()
  audio = new Audio(buildTtsUrl(sample.value[0]))
  audio.play().catch(() => { playbackError.value = true })
}
const playbackError = ref(false)
function finish(card: LessonItem, answer: Record<string, unknown>) {
  if (pending.value) return
  emit('complete', card, answer)
  if (autoCollect.value && !props.savedWords.some(w => w.toLowerCase() === card.word?.toLowerCase())) {
    emit('collectVocab', card, annotation(card))
  }
  if (mode.value === 'list') return
  if (answer.mistakes && !missed.value.includes(card.id)) missed.value.push(card.id)
  pending.value = true
  timer = setTimeout(() => move(index.value + 1, true), 550)
}
function shortcut(e: KeyboardEvent) {
  if (mode.value === 'list' || !item.value || e.altKey || e.ctrlKey || e.metaKey || pending.value) return
  if (e.key === 'ArrowLeft' && index.value > 0) move(index.value - 1)
  if (e.key === 'ArrowRight' && index.value + 1 < queue.value.length) move(index.value + 1)
}
</script>

<template>
  <section class="vocab-session" @keydown="shortcut">
    <div class="card controls">
      <button :class="{ primary: mode === 'list' }" @click="start('list')">词书浏览</button>
      <button :class="{ primary: mode === 'word' }" @click="start('word')">沉浸跟打</button>
      <button v-if="sentences.length" :class="{ primary: mode === 'sentence' }" @click="start('sentence')">
        整句训练 · {{ sentences.length }}
      </button>
      <label><input type="checkbox" v-model="autoCollect" /> 完成后自动加入复习</label>
    </div>
    <template v-if="mode === 'list'">
      <section v-for="(card, i) in cards" :key="card.id" class="card item-card">
        <div class="caption">第 {{ i + 1 }} 词 <span v-if="detail.completions[card.id]" class="badge done">已完成</span></div>
        <VocabDrill :item="card" :pack-dir="detail.pack_dir" :saved-words="savedWords"
          :completed="!!detail.completions[card.id]" @complete="finish(card, $event)"
          @collect-vocab="emit('collectVocab', card, $event)" />
      </section>
    </template>
    <section v-else-if="item" :key="mode + item.id" class="card focus">
      <p v-if="playbackError" role="alert">发音播放失败，请检查本地语音服务。</p>
      <div class="controls">
        <strong>{{ round.length ? '错项再练' : '本轮进度' }} {{ index + 1 }} / {{ queue.length }}</strong>
        <progress :max="queue.length" :value="index + 1"></progress>
        <button :disabled="!index || pending" @click="move(index - 1)">← 上一项</button>
        <button :disabled="index + 1 >= queue.length || pending" @click="move(index + 1)">下一项 →</button>
      </div>
      <VocabDrill v-if="mode === 'word'" :item="item" :pack-dir="detail.pack_dir" :saved-words="savedWords"
        immersive :completed="!!detail.completions[item.id]" @complete="finish(item, $event)"
        @collect-vocab="emit('collectVocab', item, $event)" />
      <template v-else-if="sample">
        <p>{{ sample[1] }}</p>
        <div class="controls">
          <button @click="play">▶ 朗读例句</button>
          <label><input v-model="hide" type="checkbox" /> 遮盖听写</label>

        </div>
        <QwertyTypingBox autofocus :target-word="sample[0]" :hide-word="hide" :completed="false"
          @completed="finish(item, { ...$event, mode: 'sentence', word: item.word, sentence: sample[0] })" />
        <small v-if="item.study?.atlas">例句选自 Word Atlas contributors · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · AI 生成</small>
      </template>
    </section>
    <section v-else class="card controls">
      <strong>本轮结束 · {{ missed.length }} 项需要巩固</strong>
      <button v-if="missed.length" class="primary" @click="start(mode, true)">重练错项</button>
      <button @click="start(mode)">再练一轮</button>
    </section>
  </section>
</template>

<style scoped>
.vocab-session { display: grid; gap: 14px; grid-template-columns: minmax(0,1fr); }
.controls { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; font-size: 14px; }
.controls label { display: flex; gap: 5px; align-items: center; }
.controls input { width: auto; margin: 0; }
.focus { grid-template-columns: minmax(0,1fr); max-width: 920px; width: 100%; margin: auto; display: grid; gap: 16px; }
.focus progress { accent-color: var(--primary); flex: 1; min-width: 90px; }
.focus :deep(.char-slots) { justify-content: center; }
.focus :deep(.typing-stage) { padding: 28px 16px; }
.caption, small { color: var(--muted); font-size: 13px; }
.caption { margin-bottom: 10px; }
</style>
