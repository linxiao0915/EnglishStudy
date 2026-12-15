<script setup lang="ts">
/**
 * 基于本地 spaCy 词性句法 + 77 万词 ECDICT 的双模式智能完形与语法填空组件。
 * 模式 1：考纲实词选词完形（同词性干扰项 + 词典释义解析 + 错词一键入 FSRS）
 * 模式 2：语法结构虚词填空（介词 / 连词 / 关系词 / 助动词考点训练）
 */
import { computed, ref, watch } from 'vue'
import { api } from '../api/client'
import type { PassageSentence } from '../types/models'

const props = defineProps<{
  sentences: PassageSentence[]
  position: number
  profileId?: string
  lessonId?: string
}>()

const emit = defineEmits<{
  move: [index: number]
  updated: []
}>()

type QuizMode = 'vocab' | 'grammar'
interface GeneratedQuestion {
  prompt: string
  answer: string
  lemma: string
  phonetic: string
  meaning: string
  options: string[]
  analysis: string
}

const quizMode = ref<QuizMode>('vocab')
const loading = ref(false)
const questions = ref<Array<GeneratedQuestion | null>>([])
const answers = ref<Record<string, string>>({})
const collectMsg = ref('')
const collecting = ref(false)

function fallbackLocalQuestion(idx: number): GeneratedQuestion | null {
  const text = props.sentences[idx]?.text || ''
  const tokens = text.match(/[A-Za-z]{4,}/g) || []
  const first = tokens[0]
  if (!first) return null
  const answer = tokens.reduce((a, b) => (a.length >= b.length ? a : b), first)
  const allTerms = [...new Set(props.sentences.flatMap((s) => s.text.match(/[A-Za-z]{4,}/g) || []))]
  const pool = allTerms.filter((w) => w.toLowerCase() !== answer.toLowerCase()).slice(0, 3)
  if (!pool.length) return null
  pool.splice((answer.length + idx) % (pool.length + 1), 0, answer)
  return {
    prompt: text.replace(new RegExp(`\\b${answer}\\b`), '____'),
    answer,
    lemma: answer.toLowerCase(),
    phonetic: '',
    meaning: '上下文核心实词',
    options: pool,
    analysis: `原文核心用词为 ${answer}。`,
  }
}

async function loadQuiz(): Promise<void> {
  if (!props.sentences.length) return
  loading.value = true
  collectMsg.value = ''
  try {
    const res = await api.generatePassageQuiz({
      mode: quizMode.value,
      sentences: props.sentences.slice(0, 200),
    })
    questions.value = res.questions
  } catch {
    questions.value = props.sentences.map((_, i) => fallbackLocalQuestion(i))
  } finally {
    loading.value = false
  }
}

watch([() => props.sentences, quizMode], loadQuiz, { immediate: true })
watch(() => props.position, () => {
  collectMsg.value = ''
})

const ansKey = computed(() => `${quizMode.value}:${props.position}`)
const question = computed(() => questions.value[props.position] ?? fallbackLocalQuestion(props.position))
const choice = computed(() => answers.value[ansKey.value])
const evidence = computed(() => props.sentences[props.position])

const nextValidIndex = computed(() => {
  for (let i = props.position + 1; i < props.sentences.length; i++) {
    if (questions.value[i]) return i
  }
  return props.position + 1 < props.sentences.length ? props.position + 1 : -1
})

const stats = computed(() => {
  let answered = 0
  let correct = 0
  questions.value.forEach((q, idx) => {
    const c = answers.value[`${quizMode.value}:${idx}`]
    if (q && c) {
      answered++
      if (c === q.answer) correct++
    }
  })
  return { answered, correct }
})

function selectOption(word: string): void {
  answers.value = { ...answers.value, [ansKey.value]: word }
  collectMsg.value = ''
}

function resetCurrent(): void {
  const copy = { ...answers.value }
  delete copy[ansKey.value]
  answers.value = copy
  collectMsg.value = ''
}

async function addWordToFsrs(): Promise<void> {
  if (!props.profileId || !question.value) return
  collecting.value = true
  collectMsg.value = ''
  try {
    const res = await api.collectMissedWords({
      profile_id: props.profileId,
      lesson_id: props.lessonId || 'passage-cloze',
      items: [
        {
          word: question.value.lemma || question.value.answer,
          phonetic: question.value.phonetic,
          meaning: question.value.meaning,
          source_sentence: evidence.value?.text || '',
        },
      ],
    })
    collectMsg.value = res.collected
      ? `已将「${question.value.lemma || question.value.answer}」加入 FSRS 复习队列！`
      : `「${question.value.lemma || question.value.answer}」已在生词本中，已补充本句语境。`
    emit('updated')
  } catch (err) {
    collectMsg.value = err instanceof Error ? err.message : '加入生词本失败'
  } finally {
    collecting.value = false
  }
}
</script>

<template>
  <div class="quiz">
    <div class="quiz-top">
      <div>
        <h3>智能篇章训练（spaCy 句法 + ECDICT 考纲词库驱动）</h3>
        <small v-if="stats.answered">
          本模式已作答 {{ stats.answered }} 题 · 答对 {{ stats.correct }} 题
        </small>
      </div>
      <div class="mode-switch">
        <button
          type="button"
          :class="{ primary: quizMode === 'vocab' }"
          @click="quizMode = 'vocab'"
        >
          ① 考纲实词完形
        </button>
        <button
          type="button"
          :class="{ primary: quizMode === 'grammar' }"
          @click="quizMode = 'grammar'"
        >
          ② 语法虚词填空
        </button>
      </div>
    </div>

    <p v-if="loading">正在基于本地 spaCy 词性与句法引擎出题…</p>

    <template v-else-if="question">
      <p v-if="position" class="ctx-line">{{ sentences[position - 1].text }}</p>
      <p class="blank">{{ question.prompt }}</p>
      <p v-if="position + 1 < sentences.length" class="ctx-line">{{ sentences[position + 1].text }}</p>

      <div class="options">
        <button
          v-for="word in question.options"
          :key="word"
          type="button"
          :disabled="!!choice"
          :class="{
            primary: choice === word && choice === question.answer,
            wrongOpt: choice === word && choice !== question.answer,
            rightOpt: !!choice && word === question.answer,
          }"
          @click="selectOption(word)"
        >
          {{ word }}
        </button>
      </div>

      <div v-if="choice" role="status" class="feedback-box">
        <strong :class="choice === question.answer ? 'correct' : 'wrong'">
          {{ choice === question.answer ? '✓ 回答正确！' : `✗ 原文正确用词为：${question.answer}` }}
        </strong>
        <p class="analysis">{{ question.analysis }}</p>
        <p class="evidence">原文依据：{{ evidence.text }}</p>
        <p v-if="evidence.translation" class="evidence">参考译文：{{ evidence.translation }}</p>

        <div class="options">
          <button type="button" @click="resetCurrent">重新作答</button>
          <button
            v-if="profileId"
            type="button"
            :disabled="collecting"
            @click="addWordToFsrs"
          >
            {{ collecting ? '加入中...' : `📥 将「${question.lemma || question.answer}」加入 FSRS 复习` }}
          </button>
          <button
            v-if="nextValidIndex >= 0"
            type="button"
            class="primary"
            @click="emit('move', nextValidIndex)"
          >
            下一题 →
          </button>
        </div>
        <p v-if="collectMsg" class="correct">{{ collectMsg }}</p>
      </div>
    </template>

    <div v-else class="empty-tip">
      <p>当前句不含可设空的{{ quizMode === 'grammar' ? '介词/连词/关系词' : '四字母以上核心实词' }}。</p>
      <button v-if="nextValidIndex >= 0" type="button" class="primary" @click="emit('move', nextValidIndex)">
        跳至下一道有效题（第 {{ nextValidIndex + 1 }} 句） →
      </button>
    </div>
  </div>
</template>

<style scoped>
.quiz { background: var(--surface-subtle); border-radius: 12px; padding: 16px; line-height: 1.65; display: flex; flex-direction: column; gap: 10px; }
.quiz-top { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; }
h3 { margin: 0; font-size: 16px; color: var(--text); }
small, .ctx-line, .evidence { color: var(--muted); margin: 0; }
.mode-switch, .options { display: flex; flex-wrap: wrap; gap: 8px; }
.blank { color: var(--text); font-size: 18px; font-weight: 600; margin: 4px 0; }
.options button { max-width: 100%; overflow-wrap: anywhere; }
.rightOpt { border-color: var(--success); background: var(--success-soft); color: var(--success); font-weight: 700; }
.wrongOpt { border-color: var(--danger); background: var(--danger-soft); color: var(--danger); }
.feedback-box { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 12px; display: flex; flex-direction: column; gap: 6px; }
.analysis { margin: 0; color: var(--primary-ink); font-weight: 600; font-size: 14px; }
.correct { color: var(--success); font-weight: 700; margin: 0; }
.wrong { color: var(--danger); font-weight: 700; margin: 0; }
.empty-tip { color: var(--muted); }
</style>
