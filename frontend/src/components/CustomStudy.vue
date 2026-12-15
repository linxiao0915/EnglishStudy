<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api, buildPackAssetSegmentUrl, buildPackAssetUrl, buildTtsUrl, createSubmissionId } from '../api/client'
import type { LessonDetail, LessonItem, VocabAnnotation } from '../types/models'
import PassageReader from './PassageReader.vue'
import SentencePlayer from './SentencePlayer.vue'
import TapWordText from './TapWordText.vue'
import VoiceRecorder from './VoiceRecorder.vue'
import PassageQuiz from './PassageQuiz.vue'

const props = defineProps<{
  detail: LessonDetail
  profileId: string
  initialMode?: string
  savedWords: string[]
  knownWords?: string[]
  masteredWords?: string[]
}>()
const emit = defineEmits<{
  complete: [item: LessonItem, answer: Record<string, unknown>]
  collectVocab: [item: LessonItem, vocab: VocabAnnotation]
  analyzeSentence: [text: string]
  updated: []
}>()
const modes = { read: '精读', listen: '精听', dictation: '听写', shadow: '跟读', words: '单词提取', quiz: '阅读理解' }
const mode = ref('read')
const position = ref(0)
const { lesson, pack_dir: packDir, completions } = props.detail
const passage = lesson.items[0]
const sentences = passage.sentences!
const current = computed(() => sentences[position.value])
const core = lesson.items.find(item => item.type === 'dictation')
const coreIndex = core ? sentences.findIndex(s => s.text === core.answer_text) : -1
const source = passage.audio ? buildPackAssetUrl(packDir, passage.audio) : ''
const sessionId = createSubmissionId()
const ready = ref(false)
const failed = ref(false)
let disposed = false
let saving = false
let dirty = false

// 同一轮学习串行写入，快速切句时只追加最后一次位置。
async function persist(): Promise<void> {
  dirty = true
  if (saving) return
  saving = true
  while (dirty) {
    dirty = false
    try {
      await api.savePosition(props.profileId, lesson.id, mode.value, position.value, sessionId)
      failed.value = false
    } catch {
      failed.value = true
    }
  }
  saving = false
}

async function resume(): Promise<void> {
  failed.value = false
  try {
    const saved = await api.libraryState(props.profileId, lesson.id)
    if (disposed) return
    const start = props.initialMode || saved.mode
    if (Object.hasOwn(modes, start)) mode.value = start
    let i = saved.position
    if (!saved.mode) {
      try {
        const legacy = ['listening', props.profileId, packDir, passage.id, 'position'].join(':')
        i = Number(localStorage.getItem(legacy))
      } catch { /* 无浏览器断点 */ }
    }
    position.value = Number.isInteger(i) ? Math.max(0, Math.min(i, sentences.length - 1)) : 0
    ready.value = true
    void persist()
  } catch {
    failed.value = true
  }
}
onMounted(resume)
onBeforeUnmount(() => { disposed = true })
watch([mode, position], () => { if (ready.value) void persist() }, { flush: 'sync' })

function move(i: number): void {
  if (Number.isInteger(i) && sentences[i]) position.value = i
}
function jump(event: Event): void {
  const field = event.target as HTMLInputElement
  move(field.valueAsNumber - 1)
  field.value = String(position.value + 1)
}
const exercise = computed<LessonItem>(() => ({
  id: current.value.id,
  type: 'dictation',
  prompt: position.value === coreIndex ? '核心句听写' : '单句听写练习',
  audio: current.value.start_ms != null ? passage.audio : undefined,
  sentences: [current.value],
  answer_text: current.value.text,
  translation: current.value.translation,
}))
function dictationDone(answer: Record<string, unknown>): void {
  if (core && position.value === coreIndex) emit('complete', core, answer)
}
const collected = computed(() => new Set(props.savedWords.map(w => w.toLowerCase())))

// 真原声时间轴句子按 [start_ms, end_ms] 截取原声片段做波形 AB 对比；
// 无时间轴的合成语音句子继续用离线 TTS 作为参考音。
const referenceSrc = computed(() => {
  if (current.value.start_ms != null && passage.audio) {
    const end = current.value.end_ms ?? current.value.start_ms + 8000
    return buildPackAssetSegmentUrl(packDir, passage.audio, current.value.start_ms, end)
  }
  if (current.value.text.length <= 600) return buildTtsUrl(current.value.text)
  return ''
})
</script>

<template>
  <section class="card custom-study">
    <button v-if="failed" class="notice" @click="ready ? persist() : resume()">
      {{ ready ? '学习位置未保存，点击重试' : '读取学习位置失败，点击重试' }}
    </button>
    <p v-else-if="!ready">正在读取学习位置…</p>
    <template v-if="ready">
      <nav aria-label="学习模式">
        <button v-for="(name, key) in modes" :key="key" :aria-pressed="mode === key"
          :class="{ primary: mode === key }" @click="mode = key">{{ name }}</button>
      </nav>
      <div class="position">
        <label>第 <input type="number" min="1" :max="sentences.length" :value="position + 1"
          aria-label="跳转到第几句" @change="jump" /> / {{ sentences.length }} 句</label>
        <template v-if="mode !== 'read' && mode !== 'listen'">
          <button :disabled="!position" @click="move(position - 1)">上一句</button>
          <button :disabled="position + 1 === sentences.length" @click="move(position + 1)">下一句</button>
        </template>
        <span v-if="completions[passage.id]">✓ 篇章已完成</span>
        <span v-if="core && completions[core.id]">✓ 核心句已听写</span>
        <button v-if="current" type="button" @click="emit('analyzeSentence', current.text)">🔍 精析当前句</button>
      </div>

      <PassageReader v-if="mode === 'read' || mode === 'listen'" :key="mode" :position="position"
        :blind="mode === 'listen'" :item="passage" :profile-id="profileId" :pack-dir="packDir"
        :saved-words="savedWords" :known-words="knownWords" :mastered-words="masteredWords"
        :completed="!!completions[passage.id]" @move="move"
        @complete="answer => emit('complete', passage, answer)"
        @collect-vocab="word => emit('collectVocab', passage, word)"
        @analyze-sentence="t => emit('analyzeSentence', t)"
        @updated="emit('updated')" />

      <template v-else-if="mode === 'dictation'">
        <div v-if="coreIndex >= 0 && position !== coreIndex">
          <button @click="move(coreIndex)">跳至核心句 · 第 {{ coreIndex + 1 }} 句</button>
          <p>任意句均可练习，答对核心句后计入课程进度。</p>
        </div>
        <PassageReader :key="current.id" :item="exercise" :profile-id="profileId"
          :pack-dir="packDir" :saved-words="savedWords" :known-words="knownWords" :mastered-words="masteredWords"
          :completed="!!core && position === coreIndex && !!completions[core.id]"
          @complete="dictationDone"
          @updated="emit('updated')" />
      </template>

      <template v-else-if="mode === 'shadow'">
        <SentencePlayer :sentences="[current]" :source="source" label="播放示范" />
        <TapWordText :key="current.id" :text="current.text" :saved-words="savedWords"
          :known-words="knownWords" :mastered-words="masteredWords" :profile-id="profileId"
          @collect-vocab="word => emit('collectVocab', passage, word)"
          @updated="emit('updated')" />
        <p v-if="current.translation">{{ current.translation }}</p>
        <VoiceRecorder :key="'record-' + current.id" :profile-id="profileId" :lesson-id="lesson.id"
          :item-id="current.id" :expected-text="current.text"
          :reference-audio-src="referenceSrc" />
      </template>

      <template v-else-if="mode === 'words'">
        <strong>本句查词 · 点击英文单词查看释义并加入生词本</strong>
        <TapWordText :key="current.id" :text="current.text" :saved-words="savedWords"
          :known-words="knownWords" :mastered-words="masteredWords" :profile-id="profileId"
          @collect-vocab="word => emit('collectVocab', passage, word)"
          @updated="emit('updated')" />
        <strong>全文提取 · {{ passage.key_words?.length || 0 }} 个重点词</strong>
        <div v-for="word in passage.key_words" :key="word.word" class="term">
          <div>
            <b>{{ word.word }}</b> {{ word.phonetic }}
            <p>{{ word.meaning }}</p>
            <small>{{ word.source_sentence }}</small>
          </div>
          <button :disabled="collected.has(word.word.toLowerCase())" @click="emit('collectVocab', passage, word)">
            {{ collected.has(word.word.toLowerCase()) ? '已收录' : '加入生词本' }}
          </button>
        </div>
      </template>
      <PassageQuiz v-else :sentences="sentences" :position="position" :profile-id="profileId"
        :lesson-id="lesson.id" @move="move" @updated="emit('updated')" />
    </template>
  </section>
</template>

<style scoped>
.custom-study { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; overflow-wrap: anywhere; }
nav, .position, .term { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.position { color: var(--muted); font-size: 14px; }
.position span { color: var(--success); }
.position input { width: 5em; padding: 7px; border: 1px solid var(--border); border-radius: 8px; font: inherit; }
.term { padding: 12px 0; border-top: 1px solid var(--border); }
.term > div { flex: 1 1 260px; }
.term p { margin: 5px 0; }
.term small { color: var(--muted); }
.custom-study :deep(.slot-input), .custom-study :deep(.word-btn), .custom-study :deep(.rec-audio) { max-width: 100%; }
.custom-study :deep(.slot-unit) { min-width: 0; max-width: 100%; }
@media (max-width: 560px) {
  nav { display: grid; grid-template-columns: repeat(3, 1fr); }
  nav button, .position button { padding: 8px 5px; }
}
</style>
