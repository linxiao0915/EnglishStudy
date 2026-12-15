<script setup lang="ts">
/**
 * 跨浏览器私密录音、双轨波形 AB 连播对比与本地离线语音识别（faster-whisper）评测组件。
 * 录音 100% 仅存本机受控目录，离线评测全程在本机 CPU 完成，绝不上传云端。
 */
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { api, buildRecordingAudioUrl } from '../api/client'
import type { RecordingEvaluation, RecordingItem } from '../types/models'
import WaveformCompare from './WaveformCompare.vue'

const props = defineProps<{
  profileId: string
  lessonId: string
  itemId: string
  referenceAudioSrc?: string
  expectedText?: string
}>()

const emit = defineEmits<{
  recorded: [item: RecordingItem]
  transcribed: [text: string]
}>()

const recordings = ref<RecordingItem[]>([])
const isRecording = ref(false)
const statusText = ref('')
const errorText = ref('')
const activeCompareRecId = ref('')
const evalMap = ref<Record<string, RecordingEvaluation>>({})
const evaluatingId = ref('')
const collectingMissedId = ref('')

let mediaRecorder: MediaRecorder | null = null
let disposed = false
const starting = ref(false)
onBeforeUnmount(() => {
  disposed = true
  if (mediaRecorder?.state === 'recording') mediaRecorder.stop()
  mediaRecorder?.stream.getTracks().forEach(track => track.stop())
})

const isSecure = computed(() => typeof window !== 'undefined' && window.isSecureContext)

function detectSupportedMimeType(): string {
  if (typeof MediaRecorder === 'undefined' || typeof MediaRecorder.isTypeSupported !== 'function') {
    return ''
  }
  for (const mime of ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus']) {
    if (MediaRecorder.isTypeSupported(mime)) return mime
  }
  return ''
}

async function loadRecordings(): Promise<void> {
  try {
    recordings.value = await api.listRecordings(props.profileId, props.lessonId, props.itemId)
    if (recordings.value.length > 0 && !activeCompareRecId.value) {
      activeCompareRecId.value = recordings.value[0].id
    }
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '加载录音列表失败'
  }
}

async function startRecording(): Promise<void> {
  errorText.value = ''
  if (!isSecure.value) {
    errorText.value = '当前不是安全上下文（需 localhost 或受信任 HTTPS），浏览器已禁止麦克风录音。'
    return
  }
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    errorText.value = '当前浏览器不支持录音接口。'
    return
  }

  if (starting.value || isRecording.value) return
  starting.value = true
  let stream: MediaStream | undefined
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    if (disposed) {
      stream.getTracks().forEach(track => track.stop())
      return
    }
    const captured = stream
    const mimeType = detectSupportedMimeType()
    mediaRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)
    const recorder = mediaRecorder
    const chunks: BlobPart[] = []
    const startedAt = Date.now()

    mediaRecorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) chunks.push(ev.data)
    }
    mediaRecorder.onstop = async () => {
      captured.getTracks().forEach((t) => t.stop())
      const durationMs = Math.max(0, Date.now() - startedAt)
      const finalMime = recorder.mimeType || mimeType || 'audio/webm'
      const blob = new Blob(chunks, { type: finalMime })
      try {
        statusText.value = '正在保存录音到本机...'
        const saved = await api.uploadRecording({
          profileId: props.profileId,
          lessonId: props.lessonId,
          itemId: props.itemId,
          durationMs,
          blob,
        })
        statusText.value = '已保存录音（仅存本机，可点击下方 AB 波形连播或离线发音核对）'
        activeCompareRecId.value = saved.id
        await loadRecordings()
        emit('transcribed', '')
        emit('recorded', saved)
      } catch (err) {
        errorText.value = err instanceof Error ? err.message : '上传录音失败'
        statusText.value = ''
      }
    }

    recorder.start()
    isRecording.value = true
    statusText.value = '正在录音，请自然朗读句子...'
  } catch (err) {
    stream?.getTracks().forEach(track => track.stop())
    errorText.value = err instanceof Error ? `无法启动麦克风：${err.message}` : '无法启动麦克风'
  } finally {
    starting.value = false
  }
}

function stopRecording(): void {
  if (mediaRecorder && isRecording.value) {
    mediaRecorder.stop()
    isRecording.value = false
  }
}

async function evaluateRec(recId: string): Promise<void> {
  if (!props.expectedText) return
  evaluatingId.value = recId
  errorText.value = ''
  try {
    const res = await api.evaluateRecording(recId, props.profileId, props.expectedText)
    emit('transcribed', res.transcript)
    evalMap.value = { ...evalMap.value, [recId]: res }
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '离线语音识别核对失败'
  } finally {
    evaluatingId.value = ''
  }
}

async function removeRecording(recId: string): Promise<void> {
  try {
    await api.deleteRecording(recId, props.profileId)
    emit('transcribed', '')
    if (activeCompareRecId.value === recId) activeCompareRecId.value = ''
    await loadRecordings()
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '删除录音失败'
  }
}

async function collectMissed(recId: string): Promise<void> {
  const ev = evalMap.value[recId]
  if (!ev) return
  const missedWords = ev.words
    .filter((w) => w.status === 'wrong' || w.status === 'missed')
    .map((w) => w.expected)
    .filter(Boolean)
  if (!missedWords.length) return
  collectingMissedId.value = recId
  errorText.value = ''
  try {
    const res = await api.collectMissedWords({
      profile_id: props.profileId,
      lesson_id: props.lessonId,
      items: missedWords.map((w) => ({ word: w, source_sentence: ev.expected_text })),
    })
    statusText.value = `已把 ${res.collected} 个错词/漏词加入 FSRS 复习队列（合并 ${res.merged} 个已学词）。`
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '错词回流失败'
  } finally {
    collectingMissedId.value = ''
  }
}

onMounted(loadRecordings)
watch(() => [props.profileId, props.lessonId, props.itemId], loadRecordings)
</script>

<template>
  <div class="recorder">
    <div v-if="!isSecure" class="notice">
      当前通过非 HTTPS 局域网地址访问，浏览器会拦截麦克风。请改用本机 <code>localhost</code> 或配置受信任 HTTPS。
    </div>

    <div class="rec-actions">
      <button v-if="!isRecording" type="button" class="primary" :disabled="!isSecure || starting" @click="startRecording">
        🎙 开始跟读录音
      </button>
      <button v-else type="button" class="danger" @click="stopRecording">
        ⏹ 停止并保存录音
      </button>
      <span class="hint">隐私承诺：录音与 faster-whisper 语音识别 100% 在本机运行，绝不外传。</span>
    </div>

    <div v-if="statusText" class="status-text">{{ statusText }}</div>
    <div v-if="errorText" class="err-text">{{ errorText }}</div>

    <WaveformCompare
      v-if="referenceAudioSrc && activeCompareRecId"
      :reference-src="referenceAudioSrc"
      :user-src="buildRecordingAudioUrl(activeCompareRecId, profileId)"
    />

    <div v-if="recordings.length > 0" class="rec-list">
      <div v-for="rec in recordings" :key="rec.id" class="rec-card">
        <div class="rec-row">
          <audio :src="buildRecordingAudioUrl(rec.id, profileId)" controls preload="none" class="rec-audio" />
          <span class="rec-meta">{{ Math.max(1, Math.round(rec.duration_ms / 1000)) }}s</span>
          <button
            v-if="referenceAudioSrc"
            type="button"
            @click="activeCompareRecId = rec.id"
          >
            📊 波形与AB对比
          </button>
          <button
            v-if="expectedText"
            type="button"
            class="eval-btn"
            :disabled="evaluatingId === rec.id"
            @click="evaluateRec(rec.id)"
          >
            {{ evaluatingId === rec.id ? '离线识别中...' : '🎯 离线发音核对' }}
          </button>
          <button type="button" class="danger" @click="removeRecording(rec.id)">删除</button>
        </div>

        <div v-if="evalMap[rec.id]" class="eval-panel">
          <div class="eval-head">
            <span v-if="rec.duration_ms > 0 && evalMap[rec.id].transcript">
              约 {{ Math.round(evalMap[rec.id].transcript.trim().split(/\s+/).length * 60000 / rec.duration_ms) }} 词/分钟
            </span>
            <strong>词级识别匹配度：{{ evalMap[rec.id].accuracy_percent }}%</strong>
            <span class="rec-meta">{{ evalMap[rec.id].feedback }}</span>
          </div>
          <div class="word-badges">
            <span
              v-for="(w, i) in evalMap[rec.id].words"
              :key="i"
              class="w-chip"
              :class="`st-${w.status}`"
            >
              {{ w.status === 'extra' ? '+' + w.spoken : w.expected }}
            </span>
          </div>
          <div v-if="evalMap[rec.id].words.some(w => w.status === 'wrong' || w.status === 'missed')" class="rec-actions">
            <button
              type="button"
              :disabled="collectingMissedId === rec.id"
              @click="collectMissed(rec.id)"
            >
              {{ collectingMissedId === rec.id ? '回流中...' : '📥 错词/漏词一键加入 FSRS 生词本' }}
            </button>
          </div>
          <div class="transcript-line">
            离线转写听感：<code>{{ evalMap[rec.id].transcript || '（未检测到清晰英文语音）' }}</code>
          </div>
          <div v-if="evalMap[rec.id].avg_confidence != null" class="diag-line">
            平均置信度 {{ Math.round((evalMap[rec.id].avg_confidence ?? 0) * 100) }}%
            <span v-if="evalMap[rec.id].speech_rate_wpm != null"> · 语速 {{ evalMap[rec.id].speech_rate_wpm }} 词/分</span>
            <span v-if="evalMap[rec.id].hesitations?.length"> · 🕓 卡顿 {{ evalMap[rec.id].hesitations?.length }} 处（词间停顿 &gt;0.7s）</span>
          </div>
          <div v-if="evalMap[rec.id].low_confidence_words?.length" class="diag-line mumble">
            ⚠️ 发音含糊词（建议放慢重读）：
            <span v-for="(w, i) in evalMap[rec.id].low_confidence_words" :key="i" class="mumble-chip">
              {{ w.word }}
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.recorder { display: flex; flex-direction: column; gap: 10px; padding-top: 10px; border-top: 1px dashed var(--border); }
.rec-actions, .rec-row, .eval-head, .word-badges { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.w-chip.st-extra { background: var(--violet-soft); color: var(--violet); }
.hint, .rec-meta, .transcript-line { font-size: 12px; color: var(--muted); }
.status-text { font-size: 13px; color: var(--success); }
.err-text { font-size: 13px; color: var(--danger); }
.rec-list { display: flex; flex-direction: column; gap: 8px; }
.rec-card { background: var(--surface-subtle); padding: 10px; border-radius: 8px; border: 1px solid var(--border); display: flex; flex-direction: column; gap: 8px; }
.rec-audio { height: 32px; max-width: 260px; }
.eval-btn { background: var(--primary-soft); border-color: var(--primary); color: var(--primary-ink); }
.eval-panel { background: var(--surface); border-radius: 6px; padding: 8px 10px; display: flex; flex-direction: column; gap: 6px; }
.w-chip { padding: 2px 8px; border-radius: 6px; font-size: 13px; font-weight: 600; }
.st-ok { background: var(--success-soft); color: var(--success); }
.st-wrong { background: var(--warning-soft); color: var(--warning); }
.st-missed { background: var(--danger-soft); color: var(--danger); text-decoration: line-through; }
.diag-line { font-size: 12px; color: var(--muted); display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
.diag-line.mumble { color: var(--warning); }
.mumble-chip { background: var(--warning-soft); color: var(--warning); padding: 1px 7px; border-radius: 6px; font-weight: 600; font-size: 12px; }
</style>
