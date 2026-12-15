<script setup lang="ts">
/**
 * Earthworm 风格逐词槽听写与词级纠错对比组件（对标 cuixueshe/earthworm）。
 * 按英文词槽逐词输入，支持空格自动跳下一槽、退格回上一槽、首字母提示及提交后逐词红绿对比。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api } from '../api/client'

const props = defineProps<{
  answerText: string
  translation?: string
  profileId?: string
}>()

const emit = defineEmits<{
  completed: [payload: { input: string; accuracy: number }]
  replay: []
}>()

interface WordSlot {
  expectedRaw: string
  expectedClean: string
  suffixPunct: string
}

const slotRefs = ref<HTMLInputElement[]>([])
const userInputs = ref<string[]>([])
const checked = ref(false)
const showHint = ref(false)
const startedAt = ref<number | null>(null)
const keystrokes = ref(0)

const slots = computed<WordSlot[]>(() => {
  const rawTokens = (props.answerText || '').trim().split(/\s+/).filter(Boolean)
  return rawTokens.map((tok) => {
    const match = tok.match(/^([^A-Za-z0-9']*)([A-Za-z0-9'-]+)([^A-Za-z0-9']*)$/)
    if (!match) {
      return { expectedRaw: tok, expectedClean: tok.toLowerCase(), suffixPunct: '' }
    }
    return {
      expectedRaw: match[2],
      expectedClean: match[2].toLowerCase(),
      suffixPunct: match[3] || '',
    }
  })
})

watch(
  slots,
  (list) => {
    userInputs.value = list.map(() => '')
    checked.value = false
  },
  { immediate: true },
)

const slotStatuses = computed(() =>
  slots.value.map((s, idx) => {
    const val = (userInputs.value[idx] || '').trim().toLowerCase().replace(/[^a-z0-9'-]/g, '')
    return val === s.expectedClean
  }),
)

const accuracy = computed(() => {
  if (slots.value.length === 0) return 0
  const okCount = slotStatuses.value.filter(Boolean).length
  return Math.round((okCount / slots.value.length) * 100)
})

const wrongWords = computed(() =>
  checked.value
    ? slots.value.filter((_, i) => !slotStatuses.value[i]).map((s) => s.expectedRaw)
    : [],
)

const missedMsg = ref('')
const collectingMissed = ref(false)

async function collectMissed(): Promise<void> {
  if (!props.profileId || !wrongWords.value.length) return
  collectingMissed.value = true
  missedMsg.value = ''
  try {
    const res = await api.collectMissedWords({
      profile_id: props.profileId,
      lesson_id: 'dictation',
      items: wrongWords.value.map((w) => ({ word: w, source_sentence: props.answerText })),
    })
    missedMsg.value = `已把 ${res.collected} 个错词加入 FSRS 生词本（合并 ${res.merged} 个）。`
  } catch (err) {
    missedMsg.value = err instanceof Error ? err.message : '错词回流失败'
  } finally {
    collectingMissed.value = false
  }
}

const wpm = computed(() => {
  if (!startedAt.value || keystrokes.value === 0) return null
  const minutes = Math.max(0.001, (performance.now() - startedAt.value) / 60000)
  return Math.max(1, Math.round(keystrokes.value / 5 / minutes))
})

function onKeydown(idx: number, ev: KeyboardEvent): void {
  if (ev.key === ' ' || ev.key === 'Enter') {
    ev.preventDefault()
    if (idx < slots.value.length - 1) {
      slotRefs.value[idx + 1]?.focus()
    } else {
      submitCheck()
    }
  } else if (ev.key === 'Backspace' && !userInputs.value[idx] && idx > 0) {
    ev.preventDefault()
    slotRefs.value[idx - 1]?.focus()
  } else if (ev.key.length === 1) {
    if (!startedAt.value) startedAt.value = performance.now()
    keystrokes.value += 1
  }
}

function onGlobalKeydown(ev: KeyboardEvent): void {
  if (ev.altKey && (ev.key === 'r' || ev.key === 'R')) {
    ev.preventDefault()
    emit('replay')
  } else if (ev.altKey && (ev.key === 'h' || ev.key === 'H')) {
    ev.preventDefault()
    revealFirstLetters()
  }
}

onMounted(() => window.addEventListener('keydown', onGlobalKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onGlobalKeydown))

function revealFirstLetters(): void {
  showHint.value = !showHint.value
}

function resetSlots(): void {
  userInputs.value = slots.value.map(() => '')
  checked.value = false
  startedAt.value = null
  keystrokes.value = 0
  slotRefs.value[0]?.focus()
}

function submitCheck(): void {
  checked.value = true
  if (accuracy.value === 100) {
    emit('completed', {
      input: userInputs.value.join(' ').trim(),
      accuracy: 100,
    })
  }
}
</script>

<template>
  <div class="ew-dictation">
    <div v-if="translation" class="cn-clue">中文语义提示：{{ translation }}</div>

    <div class="slots-wrap">
      <div v-for="(slot, idx) in slots" :key="idx" class="slot-unit">
        <div class="input-line">
          <input
            :ref="(el) => { if (el) slotRefs[idx] = el as HTMLInputElement }"
            v-model="userInputs[idx]"
            type="text"
            class="slot-input"
            :class="{
              ok: checked && slotStatuses[idx],
              wrong: checked && !slotStatuses[idx],
            }"
            :style="{ width: `${Math.max(4, slot.expectedRaw.length + 1.5)}ch` }"
            :placeholder="showHint ? `${slot.expectedRaw[0]}...` : `${idx + 1}`"
            autocomplete="off"
            autocapitalize="off"
            spellcheck="false"
            @keydown="onKeydown(idx, $event)"
          />
          <span v-if="slot.suffixPunct" class="punct">{{ slot.suffixPunct }}</span>
        </div>
        <small v-if="checked && !slotStatuses[idx]" class="diff-answer">
          {{ slot.expectedRaw }}
        </small>
      </div>
    </div>

    <div class="ew-actions">
      <button type="button" @click="emit('replay')">🔊 重播本句（Alt+R）</button>
      <button type="button" class="primary" @click="submitCheck">提交逐词批改（回车）</button>
      <button type="button" @click="revealFirstLetters">
        {{ showHint ? '隐藏首字母提示' : '首字母提示（Alt+H）' }}
      </button>
      <button type="button" @click="resetSlots">清空重默</button>
      <span v-if="wpm != null" class="wpm-chip">⚡ {{ wpm }} 词/分</span>
      <span v-if="checked" :class="accuracy === 100 ? 'ok-msg' : 'warn-msg'">
        词槽准确率：{{ accuracy }}%
        {{ accuracy === 100 ? '（全对通关！）' : '（红框下方已显示标准词，修正后再按回车即可通关）' }}
      </span>
    </div>

    <div v-if="profileId && wrongWords.length" class="missed-row">
      <button type="button" :disabled="collectingMissed" @click="collectMissed">
        {{ collectingMissed ? '回流中...' : `📥 错词加入 FSRS 生词本（${wrongWords.length} 个：${wrongWords.slice(0, 5).join('、')}${wrongWords.length > 5 ? '…' : ''}）` }}
      </button>
      <span v-if="missedMsg" class="ok-msg">{{ missedMsg }}</span>
    </div>
  </div>
</template>

<style scoped>
.ew-dictation {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.cn-clue {
  font-size: 14px;
  color: var(--muted);
}
.slots-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 8px;
  padding: 14px;
  background: var(--surface-subtle);
  border-radius: 10px;
  border: 1px solid var(--border);
}
.slot-unit {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.input-line {
  display: flex;
  align-items: baseline;
  gap: 2px;
}
.slot-input {
  border: none;
  border-bottom: 2px solid var(--muted);
  background: transparent;
  text-align: center;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 18px;
  font-weight: 600;
  padding: 4px 2px;
  outline: none;
}
.slot-input:focus {
  border-bottom-color: var(--primary);
  background: var(--primary-soft);
}
.slot-input.ok {
  border-bottom-color: var(--success);
  color: var(--success);
}
.slot-input.wrong {
  border-bottom-color: var(--danger);
  color: var(--danger);
  background: var(--danger-soft);
}
.punct {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-secondary);
}
.diff-answer {
  margin-top: 2px;
  font-size: 12px;
  font-weight: 700;
  color: var(--danger);
}
.ew-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.ok-msg {
  color: var(--success);
  font-weight: 700;
  font-size: 13.5px;
}
.warn-msg {
  color: var(--warning);
  font-size: 13.5px;
}
.wpm-chip {
  font-size: 12px;
  color: var(--primary-ink);
  background: var(--primary-soft);
  padding: 2px 8px;
  border-radius: 999px;
  font-weight: 700;
}
.missed-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
</style>
