<script setup lang="ts">
/**
 * 系统语法微课与即时小测组件。
 * 展示核心规则、公式卡、避坑提示、例句点读、交互式长难句剥离主干，并通过选择题即时检验理解。
 */
import { computed, ref } from 'vue'
import { buildTtsUrl } from '../api/client'
import type { GrammarExample, LessonItem } from '../types/models'

const props = defineProps<{
  item: LessonItem
  completed: boolean
}>()

const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
}>()

const selected = ref('')
const isCorrect = ref(false)
const showAnalysis = ref(false)
const hideModifiers = ref(false)
let ttsAudio: HTMLAudioElement | null = null

const grammarExamples = computed(() => (props.item.examples || []) as GrammarExample[])

function speakExample(text: string): void {
  if (!text) return
  if (ttsAudio) ttsAudio.pause()
  ttsAudio = new Audio(buildTtsUrl(text))
  ttsAudio.play().catch(() => {
    // 忽略浏览器自动播放策略限制
  })
}

function choose(optId: string): void {
  selected.value = optId
  showAnalysis.value = true
  if (optId === props.item.correct_option) {
    isCorrect.value = true
  } else {
    isCorrect.value = false
  }
  emit('complete', { selected: optId, correct: isCorrect.value })
}
</script>

<template>
  <div class="grammar-box">
    <p class="prompt">{{ item.prompt }}</p>

    <div class="rule-card">
      <div class="rule-title">{{ item.rule_title }}</div>
      <div v-if="item.formula" class="formula-box">公式骨架：<code>{{ item.formula }}</code></div>
      <p class="rule-desc">{{ item.explanation }}</p>
      <div v-if="item.pitfall" class="pitfall-box">考场避坑：{{ item.pitfall }}</div>

      <div v-if="item.chunks && item.chunks.length > 0" class="chunk-panel">
        <div class="chunk-head">
          <strong>句子主干交互解剖</strong>
          <button type="button" class="mini-btn" @click="hideModifiers = !hideModifiers">
            {{ hideModifiers ? '恢复显示修饰语' : '一键剥离修饰语（只看主干）' }}
          </button>
        </div>
        <div class="chunk-row">
          <span
            v-for="(ch, idx) in item.chunks"
            :key="idx"
            class="chunk-pill"
            :class="[`role-${ch.role}`, { dimmed: hideModifiers && ch.role === 'modifier' }]"
          >
            {{ ch.text }}
            <small>{{ ch.label }}</small>
          </span>
        </div>
      </div>

      <div v-if="grammarExamples.length > 0" class="ex-list">
        <div v-for="(ex, idx) in grammarExamples" :key="idx" class="ex-item">
          <div class="ex-top">
            <div class="ex-en">{{ ex.en }}</div>
            <button type="button" class="mini-btn" title="朗读例句" @click="speakExample(ex.en)">
              ▶ 朗读
            </button>
          </div>
          <div class="ex-cn">
            {{ ex.cn }}
            <span v-if="ex.note" class="badge">{{ ex.note }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-if="item.question" class="quiz-panel">
      <div class="question">{{ item.question }}</div>
      <div class="opt-row">
        <button
          v-for="opt in item.options || []"
          :key="opt.id"
          type="button"
          :class="{
            active: selected === opt.id,
            right: showAnalysis && opt.id === item.correct_option,
          }"
          @click="choose(opt.id)"
        >
          {{ opt.text || opt.label }}
        </button>
      </div>
      <div v-if="showAnalysis" :class="isCorrect ? 'ok-msg' : 'warn-msg'">
        {{ isCorrect ? '回答正确！' : '再看一下规则解析：' }} {{ item.analysis }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.grammar-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.prompt {
  margin: 0;
  font-weight: 600;
}
.rule-card {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
}
.rule-title {
  font-weight: 700;
  color: var(--primary-ink);
  margin-bottom: 6px;
}
.rule-desc {
  margin: 0 0 10px;
}
.formula-box {
  background: var(--primary-soft);
  color: var(--primary-ink);
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 13px;
  margin-bottom: 8px;
}
.pitfall-box {
  background: var(--warning-soft);
  border: 1px solid var(--warning);
  color: var(--warning);
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 13px;
  margin-bottom: 10px;
}
.chunk-panel {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px;
  margin-bottom: 10px;
}
.chunk-head,
.ex-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.chunk-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.chunk-pill {
  display: inline-flex;
  flex-direction: column;
  padding: 4px 8px;
  border-radius: 6px;
  font-weight: 600;
  font-size: 14px;
}
.chunk-pill small {
  font-size: 11px;
  font-weight: 500;
}
.chunk-pill.dimmed {
  opacity: 0.28;
  text-decoration: line-through;
}
.role-subject { background: var(--primary-soft); color: var(--primary-ink); }
.role-verb { background: var(--danger-soft); color: var(--danger); }
.role-object { background: var(--success-soft); color: var(--success); }
.role-clause { background: var(--violet-soft); color: var(--violet); }
.role-modifier { background: var(--surface-subtle); color: var(--text-secondary); border: 1px dashed var(--muted); }
.mini-btn {
  padding: 3px 8px;
  font-size: 12px;
  background: var(--primary-soft);
  border-color: transparent;
  color: var(--primary-ink);
}
.ex-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ex-item {
  background: var(--surface);
  border-left: 3px solid var(--primary);
  padding: 8px 10px;
  border-radius: 6px;
}
.ex-en {
  font-weight: 600;
}
.ex-cn {
  font-size: 13px;
  color: var(--muted);
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.quiz-panel {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.question {
  font-weight: 600;
}
.opt-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.opt-row button.active {
  border-color: var(--primary);
  background: var(--primary-soft);
}
.opt-row button.right {
  border-color: var(--success);
  background: var(--success-soft);
  color: var(--success);
  font-weight: 700;
}
.ok-msg {
  color: var(--success);
  font-weight: 600;
}
.warn-msg {
  color: var(--warning);
}
</style>
