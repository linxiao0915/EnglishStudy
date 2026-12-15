<script setup lang="ts">
/**
 * 统一课包学习视图。
 * 根据课包内题型动态渲染听音选图、单句跟读录音、短文重点词点读与听写，
 * 每次答题单独提交后端累加，绝不覆盖同课其他题进度。
 */
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { api, buildPackAssetUrl, buildTtsUrl, createSubmissionId } from '../api/client'
import type { AIStatus, LessonDetail, LessonItem, VocabAnnotation } from '../types/models'
import AudioPlayer from '../components/AudioPlayer.vue'
import BankedCloze from '../components/BankedCloze.vue'
import CustomStudy from '../components/CustomStudy.vue'
import GrammarLesson from '../components/GrammarLesson.vue'
import KidsImageQuiz from '../components/KidsImageQuiz.vue'
import PassageReader from '../components/PassageReader.vue'
import PhonicsCard from '../components/PhonicsCard.vue'
import ReadingComprehension from '../components/ReadingComprehension.vue'
import TapWordText from '../components/TapWordText.vue'
import VocabSession from '../components/VocabSession.vue'
import VocabDrill from '../components/VocabDrill.vue'
import VoiceRecorder from '../components/VoiceRecorder.vue'

const props = defineProps<{
  profileId: string
  lessonId: string
  retryItemId?: string
  initialMode?: string
}>()

const emit = defineEmits<{
  back: []
  updated: []
  analyzeSentence: [text: string, sourceTitle: string]
}>()

const detail = ref<LessonDetail | null>(null)
const savedWords = ref<string[]>([])
const knownWords = ref<string[]>([])
const masteredWords = ref<string[]>([])
const aiStatus = ref<AIStatus>({ available: false, models: [], default_model: '' })
const aiPartnerReplies = ref<Record<string, string>>({})
const transcripts = ref<Record<string, string>>({})
const aiBusyId = ref('')
const toast = ref('')
const errorText = ref('')

async function loadLesson(): Promise<void> {
  errorText.value = ''
  try {
    const [det, fam] = await Promise.all([
      api.getLessonDetail(props.lessonId, props.profileId),
      api.getFamiliarity(props.profileId),
    ])
    detail.value = det
    savedWords.value = fam.learning
    knownWords.value = fam.known
    masteredWords.value = fam.mastered
    if (props.retryItemId) {
      await nextTick()
      document.getElementById('exercise-' + props.retryItemId)?.scrollIntoView({ block: 'start' })
    }
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '加载课包失败'
  }
}

async function refreshFamiliarity(): Promise<void> {
  try {
    const fam = await api.getFamiliarity(props.profileId)
    savedWords.value = fam.learning
    knownWords.value = fam.known
    masteredWords.value = fam.mastered
  } catch {
    // 静默忽略，仅影响熟词染色即时刷新
  }
}

async function askAiPartner(item: LessonItem): Promise<void> {
  if (!detail.value) return
  aiBusyId.value = item.id
  try {
    const res = await api.speakingPartner({
      topic: detail.value.lesson.title,
      user_speech: transcripts.value[item.id],
      stage_label: detail.value.lesson.stage.toUpperCase(),
      model: aiStatus.value.default_model || undefined,
    })
    aiPartnerReplies.value = { ...aiPartnerReplies.value, [item.id]: res.reply }
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '调用本机 AI 陪练失败'
  } finally {
    aiBusyId.value = ''
  }
}

// 仅累计有交互的前台时间，长时间闲置不计入学习。
let lastInteraction = performance.now()
let activeMs = 0
function trackActivity(): void {
  const now = performance.now()
  if (!document.hidden && detail.value && now - lastInteraction < 60000) activeMs += now - lastInteraction
  lastInteraction = now
}
function visibilityChanged(): void { lastInteraction = performance.now() }
onMounted(() => document.addEventListener('visibilitychange', visibilityChanged))
onUnmounted(() => document.removeEventListener('visibilitychange', visibilityChanged))
const events = ['pointerdown', 'keydown']
onMounted(() => events.forEach(name => document.addEventListener(name, trackActivity)))
onUnmounted(() => events.forEach(name => document.removeEventListener(name, trackActivity)))

const pending = ref(new Map<string, () => Promise<void>>())
async function handleComplete(item: LessonItem, answer: Record<string, unknown>): Promise<void> {
  trackActivity()
  const elapsed = Math.min(86400000, Math.round(activeMs))
  activeMs = 0
  const key = createSubmissionId()
  const submit = async () => {
    try {
      const res = await api.completeItem(props.lessonId, item.id, props.profileId, answer, key, elapsed)
      const previous = detail.value?.completions[item.id]
      if (detail.value && res.completed && (!previous || previous.completed_at <= res.completed_at)) {
        detail.value.completions[item.id] = { answer: res.answer, completed_at: res.completed_at }
      }
      pending.value.delete(key)
    } catch {
      pending.value.set(key, submit)
    }
  }
  await submit()
}

async function handleCollectVocab(item: LessonItem, vocab: VocabAnnotation): Promise<void> {
  try {
    const res = await api.collectVocab({
      profile_id: props.profileId,
      word: vocab.word,
      phonetic: vocab.phonetic,
      meaning: vocab.meaning,
      lesson_id: props.lessonId,
      item_id: item.id,
      source_sentence: vocab.source_sentence,
    })
    toast.value = res.created
      ? `已加入生词本：${vocab.word}`
      : `「${vocab.word}」已在生词本中，已补充保留本课来源句。`
    if (!savedWords.value.some(w => w.toLowerCase() === vocab.word.toLowerCase())) savedWords.value.push(vocab.word)
    if (res.created) emit('updated')
    setTimeout(() => {
      toast.value = ''
    }, 3000)
  } catch (err) {
    errorText.value = err instanceof Error ? err.message : '收藏生词失败'
  }
}

function resolveShadowAudio(packDir: string, item: LessonItem): string {
  if (item.audio) return buildPackAssetUrl(packDir, item.audio)
  const fallback = item.tts_text || item.text || ''
  return fallback ? buildTtsUrl(fallback) : ''
}

onMounted(async () => {
  await loadLesson()
  try {
    aiStatus.value = await api.getAiStatus()
  } catch {
    // 未启动 Ollama 时静默忽略
  }
})
watch(() => [props.profileId, props.lessonId], loadLesson)
</script>

<template>
  <div class="lesson-page">
    <div class="top-bar">
      <button type="button" @click="emit('back')">← 返回课包列表</button>
      <div v-if="detail" class="lesson-meta">
        <h2>{{ detail.lesson.title }}</h2>
        <span class="badge">v{{ detail.lesson.version }}</span>
      </div>
    </div>

    <div v-if="toast" class="toast">{{ toast }}</div>
    <div v-if="errorText" class="notice">{{ errorText }}</div>

    <button v-if="pending.size" class="notice" @click="pending.forEach(retry => retry())">
      有 {{ pending.size }} 次作答未保存，点击重试
    </button>
    <CustomStudy
      v-if="detail && lessonId.startsWith('custom-') && detail.lesson.items[0]?.sentences?.length"
      :key="profileId + ':' + lessonId"
      :profile-id="profileId"
      :detail="detail"
      :initial-mode="initialMode"
      :saved-words="savedWords"
      :known-words="knownWords"
      :mastered-words="masteredWords"
      @complete="handleComplete"
      @collect-vocab="handleCollectVocab"
      @analyze-sentence="(t) => emit('analyzeSentence', t, detail?.lesson.title || '我的教材')"
      @updated="refreshFamiliarity"
    />
    <VocabSession
      v-else-if="detail && detail.lesson.items.length && detail.lesson.items.every(i => i.type === 'vocab_drill')"
      :profile-id="profileId"
      :detail="detail"
      :saved-words="savedWords"
      @complete="handleComplete"
      @collect-vocab="handleCollectVocab"
    />
    <div v-else-if="detail" class="item-list">
      <section v-for="(item, idx) in detail.lesson.items" :key="item.id" :id="'exercise-' + item.id" class="card item-card" :class="{ retry: retryItemId === item.id }" >
        <div class="item-head">
          <span class="step-label">第 {{ idx + 1 }} 步</span>
          <span v-if="detail.completions[item.id]" class="badge done">已完成</span>
        </div>

        <PhonicsCard
          v-if="item.type === 'phonics_card'"
          :item="item"
          :profile-id="profileId"
          :lesson-id="lessonId"
          :pack-dir="detail.pack_dir"
          :completed="Boolean(detail.completions[item.id])"
          @complete="(ans) => handleComplete(item, ans)"
          @collect-vocab="(v) => handleCollectVocab(item, v)"
        />

        <VocabDrill
          v-else-if="item.type === 'vocab_drill'"
          :item="item"
          :pack-dir="detail.pack_dir"
          :saved-words="savedWords"
          :completed="Boolean(detail.completions[item.id])"
          @complete="(ans) => handleComplete(item, ans)"
          @collect-vocab="(v) => handleCollectVocab(item, v)"
        />

        <GrammarLesson
          v-else-if="item.type === 'grammar_lesson'"
          :item="item"
          :completed="Boolean(detail.completions[item.id])"
          @complete="(ans) => handleComplete(item, ans)"
        />

        <ReadingComprehension
          :profile-id="profileId"
          :saved-answer="retryItemId === item.id ? undefined : detail.completions[item.id]?.answer"
          v-else-if="item.type === 'reading_comprehension'"
          :item="item"
          :saved-words="savedWords"
          :known-words="knownWords"
          :mastered-words="masteredWords"
          :completed="Boolean(detail.completions[item.id])"
          @complete="(ans) => handleComplete(item, ans)"
          @collect-vocab="(v) => handleCollectVocab(item, v)"
          @analyze-sentence="(t) => emit('analyzeSentence', t, detail?.lesson.title || '阅读理解')"
          @updated="refreshFamiliarity"
        />

        <BankedCloze
          v-else-if="item.type === 'banked_cloze'"
          :item="item"
          :profile-id="profileId"
          :lesson-id="lessonId"
          :saved-answer="retryItemId === item.id ? undefined : detail.completions[item.id]?.answer"
          @complete="(ans) => handleComplete(item, ans)"
          @updated="refreshFamiliarity"
        />

        <KidsImageQuiz
          v-else-if="item.type === 'listen_choose_image'"
          :item="item"
          :pack-dir="detail.pack_dir"
          :completed="Boolean(detail.completions[item.id])"
          @complete="(ans) => handleComplete(item, ans)"
          @collect-vocab="(v) => handleCollectVocab(item, v)"
        />

        <div v-else-if="item.type === 'sentence_shadow'" class="shadow-box">
          <p class="prompt">{{ item.prompt }}</p>
          <TapWordText
            v-if="item.text"
            :text="item.text"
            :key-words="item.vocab"
            :saved-words="savedWords"
            :known-words="knownWords"
            :mastered-words="masteredWords"
            :profile-id="profileId"
            @collect-vocab="(v) => handleCollectVocab(item, v)"
            @updated="refreshFamiliarity"
          />
          <p class="shadow-cn">{{ item.translation }}</p>
          <AudioPlayer
            v-if="resolveShadowAudio(detail.pack_dir, item)"
            :src="resolveShadowAudio(detail.pack_dir, item)"
            label="单句重播"
          />
          <VoiceRecorder
            :profile-id="profileId"
            :lesson-id="lessonId"
            :item-id="item.id"
            :reference-audio-src="resolveShadowAudio(detail.pack_dir, item)"
            :expected-text="item.text || item.tts_text"
            @transcribed="(s) => { transcripts[item.id] = s; aiPartnerReplies[item.id] = '' }"
            @recorded="() => handleComplete(item, { shadowed: true })"
          />
          <div class="shadow-actions">
            <button
              v-for="v in item.vocab || []"
              :key="v.word"
              type="button"
              @click="handleCollectVocab(item, v)"
            >
              + 收藏生词 {{ v.word }}
            </button>
            <button type="button" class="primary" @click="handleComplete(item, { shadowed: true })">
              {{ detail.completions[item.id] ? '已标记跟读完成' : '标记本题跟读完成' }}
            </button>
            <button
              v-if="item.text"
              type="button"
              @click="emit('analyzeSentence', item.text, detail?.lesson.title || '口语跟读')"
            >
              🔍 句法精析
            </button>
            <button
              v-if="aiStatus.available"
              type="button"
              :disabled="aiBusyId === item.id || !transcripts[item.id]"
              @click="askAiPartner(item)"
            >
              {{ aiBusyId === item.id ? '考官思考中...' : transcripts[item.id] ? '本地 AI 考官追问' : '评测录音后可追问' }}
            </button>
          </div>
          <div v-if="aiPartnerReplies[item.id]" class="ai-partner-box">
            {{ aiPartnerReplies[item.id] }}
          </div>
        </div>

        <PassageReader
          :profile-id="profileId"
          v-else
          :item="item"
          :pack-dir="detail.pack_dir"
          :saved-words="savedWords"
          :known-words="knownWords"
          :mastered-words="masteredWords"
          :completed="Boolean(detail.completions[item.id])"
          @complete="(ans) => handleComplete(item, ans)"
          @collect-vocab="(v) => handleCollectVocab(item, v)"
          @analyze-sentence="(t) => emit('analyzeSentence', t, detail?.lesson.title || '精听课文')"
          @updated="refreshFamiliarity"
        />
      </section>
    </div>
  </div>
</template>

<style scoped>
.item-card.retry { border-color: var(--warning); }
.lesson-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.top-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}
.lesson-meta {
  min-width: 0;
  overflow-wrap: anywhere;
  display: flex;
  gap: 8px;
  align-items: center;
}
.lesson-meta h2 {
  margin: 0;
  font-size: 20px;
}
.toast {
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--success-soft);
  color: var(--success);
  font-weight: 600;
}
.item-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.item-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.step-label {
  font-size: 13px;
  color: var(--muted);
}
.shadow-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.prompt {
  margin: 0;
  font-weight: 600;
}
.shadow-en {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
}
.shadow-cn {
  margin: 0;
  color: var(--muted);
}
.shadow-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.ai-partner-box {
  white-space: pre-wrap;
  background: var(--cyan-soft);
  border: 1px solid var(--cyan);
  color: var(--cyan);
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 13.5px;
}
</style>
