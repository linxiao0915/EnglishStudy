<script setup lang="ts">
/**
 * Qwerty Learner / TypeWords 风格逐字母防错跟打组件。
 * 支持肌肉记忆逐键校验、按错抖动阻断、遮盖默写、实时准确率统计与一键重打。
 */
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'

const props = defineProps<{
  targetWord: string
  hideWord: boolean
  completed: boolean
  autofocus?: boolean
}>()

const emit = defineEmits<{
  completed: [stats: { accuracy: number; mistakes: number; wpm: number }]
}>()

const hiddenInputRef = ref<HTMLInputElement | null>(null)
const typedIndex = ref(0)
let startedAt = 0
const wpm = ref(0)
const mistakes = ref(0)
const totalKeys = ref(0)
const wrongFlash = ref(false)
const focused = ref(false)
const finished = ref(false)
let flashTimer: ReturnType<typeof setTimeout> | null = null

const chars = computed(() => Array.from((props.targetWord || '').trim()))
const accuracy = computed(() =>
  totalKeys.value > 0 ? Math.max(0, Math.round(((totalKeys.value - mistakes.value) / totalKeys.value) * 100)) : 100,
)

function resetTyping(): void {
  typedIndex.value = 0
  mistakes.value = 0
  totalKeys.value = 0
  wrongFlash.value = false
  finished.value = false
  hiddenInputRef.value?.focus()
}

function focusBox(): void {
  hiddenInputRef.value?.focus()
}

onMounted(() => { if (props.autofocus) focusBox() })
onUnmounted(() => { if (flashTimer) clearTimeout(flashTimer) })

function triggerWrongFlash(): void {
  wrongFlash.value = false
  if (flashTimer) clearTimeout(flashTimer)
  requestAnimationFrame(() => {
    wrongFlash.value = true
    flashTimer = setTimeout(() => {
      wrongFlash.value = false
    }, 320)
  })
}

function handleCharInput(rawChar: string): void {
  if (!rawChar || finished.value || typedIndex.value >= chars.value.length) return
  const expected = chars.value[typedIndex.value]
  if (!totalKeys.value) {
    startedAt = performance.now()
    wpm.value = 0
  }
  totalKeys.value += 1
  if (rawChar.toLowerCase().replace(/[’‘]/g, "'") === expected.toLowerCase().replace(/[’‘]/g, "'")) {
    typedIndex.value += 1
    wrongFlash.value = false
    if (typedIndex.value >= chars.value.length) {
      finished.value = true
      const duration = performance.now() - startedAt
      // 每五个字符计一个标准词，跳过粘贴和极短输入。
      if (duration >= 500) wpm.value = Math.round((typedIndex.value - 1) * 12000 / duration)
      emit('completed', { accuracy: accuracy.value, mistakes: mistakes.value, wpm: wpm.value })
    }
  } else {
    mistakes.value += 1
    triggerWrongFlash()
  }
}

function onInput(event: Event): void {
  const input = event.target as HTMLInputElement
  const value = input.value
  input.value = ''
  for (const ch of Array.from(value)) {
    handleCharInput(ch)
  }
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    resetTyping()
  }
}

watch(
  () => props.targetWord,
  () => {
    typedIndex.value = 0
    mistakes.value = 0
    totalKeys.value = 0
    wrongFlash.value = false
    finished.value = false
  },
)
</script>

<template>
  <div class="qwerty-wrap">
    <div
      class="typing-stage"
      :class="{ focused, finished, shake: wrongFlash }"
      @click="focusBox"
    >
      <input
        ref="hiddenInputRef"
        type="text"
        class="ghost-input"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        aria-label="逐字母跟打输入框"
        @input="onInput"
        @keydown="onKeydown"
        @focus="focused = true"
        @blur="focused = false"
      />
      <div class="char-slots">
        <span
          v-for="(ch, idx) in chars"
          :key="idx"
          class="char-cell"
          :class="{
            typed: idx < typedIndex,
            active: idx === typedIndex && !finished,
            wrong: idx === typedIndex && wrongFlash,
            space: ch === ' ',
          }"
        >
          <template v-if="idx < typedIndex">{{ ch === ' ' ? '␣' : ch }}</template>
          <template v-else-if="hideWord">{{ ch === ' ' ? '␣' : '•' }}</template>
          <template v-else>{{ ch === ' ' ? '␣' : ch }}</template>
        </span>
      </div>
      <div class="stage-hint">
        <span v-if="finished" class="done-hint">跟打通关！准确率 {{ accuracy }}%</span>
        <span v-else-if="focused">请直接按键输入第 {{ typedIndex + 1 }} / {{ chars.length }} 个字符（按 Esc 重打）</span>
        <span v-else>点击此处开始逐字母肌肉记忆跟打（按错自动提示不前进）</span>
      </div>
    </div>

    <div class="stats-bar">
      <span>进度：{{ typedIndex }} / {{ chars.length }}</span>
      <span>错误：{{ mistakes }} 次</span>
      <span>准确率：{{ accuracy }}%</span>
      <span v-if="finished && wpm">{{ wpm }} WPM</span>
      <button type="button" class="mini-reset" @click="resetTyping">重新输入</button>
    </div>
  </div>
</template>

<style scoped>
.qwerty-wrap {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.typing-stage {
  position: relative;
  border: 2px solid var(--border);
  border-radius: 10px;
  padding: 14px 16px;
  background: var(--surface);
  cursor: text;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.typing-stage.focused {
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
}
.typing-stage.finished {
  border-color: var(--success);
  background: var(--success-soft);
}
.ghost-input {
  position: absolute;
  opacity: 0;
  width: 1px;
  height: 1px;
  pointer-events: none;
}
.char-slots {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 1px;
}
.char-cell {
  min-width: 18px;
  text-align: center;
  color: var(--muted);
  border-bottom: 3px solid transparent;
  padding: 2px 2px;
  border-radius: 4px;
}
.char-cell.typed {
  color: var(--success);
}
.char-cell.active {
  color: var(--primary-ink);
  border-bottom-color: var(--primary);
  background: var(--primary-soft);
}
.char-cell.wrong {
  color: var(--danger);
  border-bottom-color: var(--danger);
  background: var(--danger-soft);
}
.char-cell.space {
  min-width: 16px;
}
.stage-hint {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--muted);
}
.done-hint {
  color: var(--success);
  font-weight: 700;
}
.stats-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  font-size: 13px;
  color: var(--muted);
}
.mini-reset {
  margin-left: auto;
  padding: 4px 10px;
  font-size: 12px;
}
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-5px); }
  75% { transform: translateX(5px); }
}
@media (prefers-reduced-motion: no-preference) {
.shake {
  animation: shake 0.25s ease-in-out;
}
}
</style>
