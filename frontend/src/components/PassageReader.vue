<script setup lang="ts">
/**
 * 三阶精听（盲听 / 英文点词 / 中英双语）+ 任意词离线查词 + Earthworm 逐词槽听写组件。
 * 对标开源项目 Enjoy App (everyone-can-use-english)、Lute-v3 与 cuixueshe/earthworm。
 */
import { computed, ref, watch } from 'vue'
import { buildPackAssetUrl, hasSpeakableEnglish } from '../api/client'
import type { LessonItem, VocabAnnotation } from '../types/models'
import SentencePlayer from './SentencePlayer.vue'
import AudioPlayer from './AudioPlayer.vue'
import EarthwormDictation from './EarthwormDictation.vue'
import TapWordText from './TapWordText.vue'

const props = defineProps<{
  item: LessonItem
  packDir: string
  profileId?: string
  savedWords?: string[]
  knownWords?: string[]
  masteredWords?: string[]
  completed: boolean
  position?: number
  blind?: boolean
}>()

const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
  collectVocab: [vocab: VocabAnnotation]
  move: [position: number]
  analyzeSentence: [text: string]
  updated: []
}>()

const listenStage = ref<'blind' | 'en' | 'bilingual'>(props.blind ? 'blind' : 'en')
const dictationMode = ref<'slots' | 'free'>('slots')
const freeInput = ref('')
const freeResult = ref<{ ok: boolean; message: string } | null>(null)
const player = ref<InstanceType<typeof SentencePlayer>>()
const active = ref(-1)
const saved = ref<string[]>([])
const onlySaved = ref(false)
const page = ref(0)
const pageSize = 40
const audioSrc = computed(() => props.item.audio ? buildPackAssetUrl(props.packDir, props.item.audio) : '')
const sentences = computed(() => {
  if (props.item.sentences?.length) return props.item.sentences
  const text = props.item.tts_text || props.item.answer_text
  return text && !audioSrc.value ? [{ text, id: props.item.id, translation: '' }] : []
})
const hasTimeline = computed(() => Boolean(audioSrc.value && props.item.sentences?.length &&
  props.item.sentences.every(s => s.start_ms != null && s.end_ms != null)))
const visible = computed(() => onlySaved.value
  ? sentences.value.filter(s => saved.value.includes(s.id)) : sentences.value)
const pageCount = computed(() => Math.ceil(visible.value.length / pageSize))
const rows = computed(() => visible.value.slice(page.value * pageSize, (page.value + 1) * pageSize))
const key = computed(() => ['listening', props.profileId, props.packDir, props.item.id].join(':'))
watch(key, value => {
  onlySaved.value = false
  page.value = 0
  saved.value = []
  try {
    const ids = JSON.parse(localStorage.getItem(value + ':saved') || '[]')
    if (Array.isArray(ids)) saved.value = ids
  } catch { /* 仍可在当前页面练习 */ }
}, { immediate: true })

function move(i: number): void {
  if (props.position == null || !visible.value[i]) return
  const fullIndex = onlySaved.value ? sentences.value.indexOf(visible.value[i]) : i
  if (fullIndex >= 0) emit('move', fullIndex)
}

watch([() => props.position, onlySaved], ([position, reviewing]) => {
  if (position == null) return
  const index = reviewing ? visible.value.indexOf(sentences.value[position]) : position
  if (index < 0) return
  page.value = Math.floor(index / pageSize)
  player.value?.seek(index)
}, { immediate: true, flush: 'post' })

function toggleSaved(id: string): void {
  if (saved.value.includes(id)) saved.value = saved.value.filter(s => s !== id)
  else saved.value.push(id)
  if (!saved.value.length) onlySaved.value = false
  page.value = Math.max(0, Math.min(page.value, pageCount.value - 1))
  try { localStorage.setItem(key.value + ':saved', JSON.stringify(saved.value)) } catch { /* 仅当前会话 */ }
}

function follow(i: number): void {
  active.value = i
  if (i >= 0) {
    page.value = Math.floor(i / pageSize)
    move(i)
  }
}

function normalizeText(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim()
}

function checkFreeDictation(): void {
  const expected = normalizeText(props.item.answer_text || '')
  const actual = normalizeText(freeInput.value)
  if (!actual) {
    freeResult.value = { ok: false, message: '请先输入听到的英文句子。' }
    return
  }
  if (actual === expected) {
    freeResult.value = { ok: true, message: '整句听写完全正确！' }
    emit('complete', { input: freeInput.value.trim(), correct: true, mode: 'free' })
  } else {
    freeResult.value = { ok: false, message: `与参考句有差异。参考句：${props.item.answer_text}` }
  }
}
</script>

<template>
  <div class="reader-box">
    <p class="prompt">{{ item.prompt }}</p>
    <AudioPlayer v-if="audioSrc && !hasTimeline" :src="audioSrc" label="播放原声" />
    <SentencePlayer
      v-if="visible.length"
      ref="player"
      :source="audioSrc"
      :initial-position="onlySaved ? undefined : position"
      :sentences="visible"
      :storage-key="key + (onlySaved ? ':review' : ':position')"
      :label="hasTimeline ? '播放原声' : item.type === 'dictation' ? '听写朗读' : '分句朗读'"
      @active="follow"
    />
    <small v-if="audioSrc && !hasTimeline && visible.length">此课包未提供时间轴，分句使用合成语音。</small>

    <!-- 三阶精听与任意词离线点查模式 -->
    <template v-if="item.type === 'passage_tap_word'">
      <div class="stage-bar">
        <button type="button" :class="{ primary: listenStage === 'blind' }" @click="listenStage = 'blind'">
          1. 盲听模式（遮盖字幕）
        </button>
        <button type="button" :class="{ primary: listenStage === 'en' }" @click="listenStage = 'en'">
          2. 英文点词（点任意词即查）
        </button>
        <button type="button" :class="{ primary: listenStage === 'bilingual' }" @click="listenStage = 'bilingual'">
          3. 中英双语精读
        </button>
        <button v-if="saved.length" type="button" :class="{ primary: onlySaved }" @click="onlySaved = !onlySaved; page = 0">
          {{ onlySaved ? '返回全文' : '复习难句（' + saved.length + '）' }}
        </button>
      </div>

      <div v-if="listenStage === 'blind'" class="blind-mask" @click="listenStage = 'en'">
        🎧 当前处于<strong>盲听抓大意模式</strong>（字幕已隐藏）。建议先盲听 1–2 遍，再点击此处或上方按钮展开英文字幕核对。
      </div>

      <div v-else class="passage-body">
        <div v-if="pageCount > 1" class="actions">
          <button type="button" :disabled="!page" @click="page--; move(page * pageSize)">上一组</button>
          <span>第 {{ page + 1 }} / {{ pageCount }} 组 · 共 {{ visible.length }} 句</span>
          <button type="button" :disabled="page >= pageCount - 1" @click="page++; move(page * pageSize)">下一组</button>
        </div>
        <div v-for="(sent, i) in rows" :key="sent.id" class="sentence-block"
          :class="{ current: (active < 0 && !onlySaved ? position : active) === page * pageSize + i }">
          <div class="sent-row">
            <button v-if="position != null" type="button" class="mini-play" title="从这句继续学习" @click="move(page * pageSize + i)">
              {{ onlySaved ? sentences.indexOf(sent) + 1 : page * pageSize + i + 1 }}
            </button>
            <button
              type="button"
              class="mini-play"
              :disabled="!hasTimeline && !hasSpeakableEnglish(sent.text)"
              :title="!hasTimeline && !hasSpeakableEnglish(sent.text) ? '纯中文行无需英文朗读' : '单句精听播放'"
              @click="player?.playSentence(page * pageSize + i)"
            >
              ▶
            </button>
            <button type="button" class="mini-play" :aria-pressed="saved.includes(sent.id)" title="标记难句（保存在本机）" @click="toggleSaved(sent.id)">
              {{ saved.includes(sent.id) ? '★' : '☆' }}
            </button>
            <button type="button" class="mini-play" title="句法结构精析" @click="emit('analyzeSentence', sent.text)">
              🔍
            </button>
            <div class="sent-content" @click="move(page * pageSize + i)">
              <TapWordText
                :text="sent.text"
                :key-words="item.key_words"
                :saved-words="savedWords"
                :known-words="knownWords"
                :mastered-words="masteredWords"
                :profile-id="profileId"
                @collect-vocab="(v) => emit('collectVocab', v)"
                @updated="() => emit('updated')"
              />
              <p v-if="listenStage === 'bilingual'" class="cn-line">{{ sent.translation }}</p>
            </div>
          </div>
        </div>
      </div>

      <div class="actions">
        <button type="button" class="primary" @click="emit('complete', { read: true, stage: listenStage })">
          {{ completed ? '已标记完成' : position != null ? '标记本篇学习完成' : '标记本段精听完成' }}
        </button>
      </div>
    </template>

    <!-- Earthworm 逐词槽听写 + 自由听写切换模式 -->
    <template v-else-if="item.type === 'dictation'">
      <div class="stage-bar">
        <button type="button" :class="{ primary: dictationMode === 'slots' }" @click="dictationMode = 'slots'">
          逐词槽听写（Earthworm 模式）
        </button>
        <button type="button" :class="{ primary: dictationMode === 'free' }" @click="dictationMode = 'free'">
          整句自由输入
        </button>
      </div>

      <EarthwormDictation
        v-if="dictationMode === 'slots' && item.answer_text"
        :answer-text="item.answer_text"
        :translation="item.translation"
        :profile-id="profileId"
        @completed="(res) => emit('complete', { input: res.input, correct: true, mode: 'earthworm' })"
        @replay="player?.playSentence(0)"
      />

      <template v-else>
        <textarea
          v-model="freeInput"
          rows="3"
          class="dict-input"
          placeholder="请在此输入听到的完整英文句子..."
        />
        <div class="actions">
          <button type="button" class="primary" @click="checkFreeDictation">提交核对</button>
        </div>
        <div v-if="freeResult" :class="freeResult.ok ? 'ok-msg' : 'warn-msg'">
          {{ freeResult.message }}
        </div>
      </template>

      <div v-if="(item.vocab || []).length > 0" class="actions">
        <button
          v-for="v in item.vocab || []"
          :key="v.word"
          type="button"
          @click="emit('collectVocab', v)"
        >
          + 收藏生词 {{ v.word }}
        </button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.reader-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.prompt {
  margin: 0;
  font-weight: 600;
}
.stage-bar,
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.blind-mask {
  padding: 22px 16px;
  border-radius: 10px;
  border: 2px dashed var(--primary);
  background: var(--primary-soft);
  color: var(--primary-ink);
  cursor: pointer;
  text-align: center;
}
.passage-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  padding: 18px 20px;
  border-radius: 12px;
}
.sentence-block { border-radius: 8px; padding: 4px; }
.current { background: var(--primary-soft); box-shadow: inset 3px 0 var(--primary); }
.sent-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
.sent-content {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}
@media (max-width: 540px) {
  .passage-body { padding: 6px; }
  .mini-play { padding: 4px; }
  .sent-row { gap: 4px; }
}
.mini-play {
  margin-top: 4px;
  padding: 2px 8px;
  font-size: 12px;
  background: var(--primary-soft);
  border-color: transparent;
  color: var(--primary-ink);
}
.cn-line {
  margin: 4px 0 0;
  font-size: 14px;
  color: var(--muted);
}
.dict-input {
  width: 100%;
  padding: 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.ok-msg { color: var(--success); font-weight: 600; }
.warn-msg { color: var(--warning); }
</style>
