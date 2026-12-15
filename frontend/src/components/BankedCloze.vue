<script setup lang="ts">
/**
 * 四六级真题「15 选 10 选词填空（Banked Cloze）」交互练习组件。
 * 支持点击空白槽联动 15 词词库填词、已选词自动置灰防重选、交卷逐空批改（词性槽/依据/竞争词解析）及错词一键入 FSRS。
 */
import { computed, ref, watch } from 'vue'
import { api } from '../api/client'
import type { BankedClozeBlank, BankedClozeOption, LessonItem } from '../types/models'

const props = defineProps<{
  item: LessonItem
  profileId?: string
  lessonId?: string
  savedAnswer?: Record<string, unknown>
}>()

const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
  updated: []
}>()

const wordBank = computed<BankedClozeOption[]>(() => props.item.word_bank || [])
const blanks = computed<BankedClozeBlank[]>(() => props.item.blanks || [])
const bankMap = computed(() => {
  const m = new Map<string, string>()
  for (const w of wordBank.value) m.set(w.id, w.word)
  return m
})

const selections = ref<Record<number, string>>({})
const activeBlank = ref<number>(0)
const submitted = ref(false)
const collectMsg = ref('')
const collecting = ref(false)

watch(
  () => [props.item.id, props.savedAnswer],
  () => {
    collectMsg.value = ''
    const saved = props.savedAnswer?.selections as Record<string, string> | undefined
    if (saved && typeof saved === 'object') {
      const next: Record<number, string> = {}
      for (const [k, v] of Object.entries(saved)) next[Number(k)] = String(v)
      selections.value = next
      submitted.value = true
    } else {
      selections.value = {}
      submitted.value = false
    }
    activeBlank.value = blanks.value[0]?.no ?? 26
  },
  { immediate: true },
)

const usedLetters = computed(() => new Set(Object.values(selections.value).filter(Boolean)))

// 按 (26)______ / __(26)__ 占位符切分短文，渲染交互空白槽
const segments = computed(() => {
  const raw = props.item.passage_text || ''
  const parts = raw.split(/(\(\d+\)\s*_{2,}|_{2,}\s*\(\d+\)\s*_{2,})/g)
  return parts.map((chunk) => {
    const m = chunk.match(/\((\d+)\)/)
    if (m && blanks.value.some((b) => b.no === Number(m[1]))) {
      return { isBlank: true, no: Number(m[1]), text: chunk }
    }
    return { isBlank: false, no: 0, text: chunk }
  })
})

function pickWord(letter: string): void {
  if (submitted.value || !activeBlank.value) return
  const next = { ...selections.value }
  // 同一词限用一次：若此前被其他空使用则自动释放
  for (const [k, v] of Object.entries(next)) {
    if (v === letter && Number(k) !== activeBlank.value) delete next[Number(k)]
  }
  next[activeBlank.value] = letter
  selections.value = next
  const nextEmpty = blanks.value.find((b) => !next[b.no])
  if (nextEmpty) activeBlank.value = nextEmpty.no
}

function clearBlank(no: number): void {
  if (submitted.value) return
  const next = { ...selections.value }
  delete next[no]
  selections.value = next
  activeBlank.value = no
}

const scoreInfo = computed(() => {
  let right = 0
  for (const b of blanks.value) {
    if (selections.value[b.no] === b.answer) right++
  }
  return { right, total: blanks.value.length }
})

const wrongBlanks = computed(() =>
  submitted.value ? blanks.value.filter((b) => selections.value[b.no] !== b.answer) : [],
)

function submitCloze(): void {
  submitted.value = true
  emit('complete', {
    selections: selections.value,
    right: scoreInfo.value.right,
    total: scoreInfo.value.total,
    correct: scoreInfo.value.right === scoreInfo.value.total,
  })
}

function retryCloze(): void {
  selections.value = {}
  submitted.value = false
  collectMsg.value = ''
  activeBlank.value = blanks.value[0]?.no ?? 26
}

async function collectWrongWords(): Promise<void> {
  if (!props.profileId || !wrongBlanks.value.length) return
  collecting.value = true
  collectMsg.value = ''
  try {
    const res = await api.collectMissedWords({
      profile_id: props.profileId,
      lesson_id: props.lessonId || 'banked-cloze',
      items: wrongBlanks.value.map((b) => ({
        word: b.word,
        source_sentence: `选词填空第 ${b.no} 空正确答案：${b.answer}) ${b.word}`,
      })),
    })
    collectMsg.value = `已将 ${res.collected} 个错词加入 FSRS 复习队列（合并 ${res.merged} 个）！`
    emit('updated')
  } catch (err) {
    collectMsg.value = err instanceof Error ? err.message : '加入生词本失败'
  } finally {
    collecting.value = false
  }
}
</script>

<template>
  <div class="cloze-wrap">
    <p class="prompt">{{ item.prompt }}</p>

    <!-- 15 词词库面板 -->
    <div class="bank-box" aria-label="15词词库">
      <div class="bank-head">
        <strong>词库（点击上方空白槽后点选下方单词，每词限用一次）</strong>
        <span class="muted">当前选中：第 {{ activeBlank }} 空</span>
      </div>
      <div class="bank-grid">
        <button
          v-for="opt in wordBank"
          :key="opt.id"
          type="button"
          class="bank-chip"
          :class="{ used: usedLetters.has(opt.id) }"
          :disabled="submitted"
          @click="pickWord(opt.id)"
        >
          <span class="chip-key">{{ opt.id }}</span>
          <span>{{ opt.word }}</span>
        </button>
      </div>
    </div>

    <!-- 带交互空白槽的真题短文 -->
    <div class="cloze-passage">
      <template v-for="(seg, idx) in segments" :key="idx">
        <button
          v-if="seg.isBlank"
          type="button"
          class="blank-slot"
          :class="{
            active: !submitted && activeBlank === seg.no,
            filled: !submitted && Boolean(selections[seg.no]),
            ok: submitted && selections[seg.no] === blanks.find((b) => b.no === seg.no)?.answer,
            wrong: submitted && selections[seg.no] !== blanks.find((b) => b.no === seg.no)?.answer,
          }"
          :title="submitted ? '' : '点击选中此空（已填时双击清空）'"
          @click="activeBlank = seg.no"
          @dblclick="clearBlank(seg.no)"
        >
          <span class="slot-no">{{ seg.no }}</span>
          <span class="slot-val">
            {{ selections[seg.no] ? `${selections[seg.no]}) ${bankMap.get(selections[seg.no])}` : '____' }}
          </span>
        </button>
        <span v-else>{{ seg.text }}</span>
      </template>
    </div>

    <!-- 交卷与操作栏 -->
    <div class="action-bar">
      <button v-if="!submitted" type="button" class="primary" @click="submitCloze">
        交卷批改（已填 {{ Object.keys(selections).length }} / {{ blanks.length }}）
      </button>
      <template v-else>
        <strong class="score-pill">本次得分：{{ scoreInfo.right }} / {{ scoreInfo.total }}</strong>
        <button type="button" @click="retryCloze">清空重做</button>
        <button
          v-if="profileId && wrongBlanks.length"
          type="button"
          class="primary"
          :disabled="collecting"
          @click="collectWrongWords"
        >
          {{ collecting ? '回流中...' : `📥 将 ${wrongBlanks.length} 个错词一键加入 FSRS 复习` }}
        </button>
        <span v-if="collectMsg" class="ok-txt">{{ collectMsg }}</span>
      </template>
    </div>

    <!-- 交卷后逐空精解 -->
    <div v-if="submitted" class="analysis-list">
      <div
        v-for="b in blanks"
        :key="b.no"
        class="ana-row"
        :class="{ okRow: selections[b.no] === b.answer, errRow: selections[b.no] !== b.answer }"
      >
        <div class="ana-head">
          <strong>第 {{ b.no }} 空：正确答案 {{ b.answer }}) {{ b.word }}</strong>
          <span v-if="selections[b.no] === b.answer" class="ok-txt">✓ 正确</span>
          <span v-else class="err-txt">
            ✗ 你的选择：{{ selections[b.no] ? `${selections[b.no]}) ${bankMap.get(selections[b.no])}` : '未填' }}
          </span>
        </div>
        <p v-if="b.analysis" class="ana-body">{{ b.analysis }}</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.cloze-wrap { display: flex; flex-direction: column; gap: 14px; }
.prompt { margin: 0; font-weight: 600; color: var(--text); }
.bank-box {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.bank-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; font-size: 13px; }
.muted { color: var(--muted); }
.bank-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(132px, 1fr)); gap: 6px; }
.bank-chip {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 9px;
  font-size: 13.5px;
  text-align: left;
  background: var(--surface);
  color: var(--text);
}
.bank-chip.used { opacity: 0.48; text-decoration: line-through; }
.chip-key { font-weight: 800; color: var(--primary-ink); }
.cloze-passage {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 18px 20px;
  font-family: var(--reading-font);
  font-size: 17.5px;
  line-height: 2.05;
  color: var(--text);
  max-width: 78ch;
  white-space: pre-wrap;
}
.blank-slot {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  margin: 0 3px;
  border-radius: 7px;
  border: 1.5px solid var(--border-strong);
  background: var(--surface);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  font-size: 14px;
  vertical-align: baseline;
}
.blank-slot.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary-ink); }
.blank-slot.filled { border-color: var(--primary); font-weight: 700; }
.blank-slot.ok { border-color: var(--success); background: var(--success-soft); color: var(--success); font-weight: 700; }
.blank-slot.wrong { border-color: var(--danger); background: var(--danger-soft); color: var(--danger); font-weight: 700; }
.slot-no { font-size: 11px; font-weight: 800; opacity: 0.75; }
.action-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.score-pill { color: var(--primary-ink); background: var(--primary-soft); padding: 4px 12px; border-radius: 999px; }
.analysis-list { display: flex; flex-direction: column; gap: 8px; }
.ana-row {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--border-strong);
  border-radius: 10px;
  padding: 10px 12px;
}
.ana-row.okRow { border-left-color: var(--success); }
.ana-row.errRow { border-left-color: var(--danger); }
.ana-head { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 14px; }
.ana-body { margin: 6px 0 0; font-size: 13px; color: var(--text-secondary); line-height: 1.65; }
.ok-txt { color: var(--success); font-weight: 700; font-size: 13px; }
.err-txt { color: var(--danger); font-weight: 700; font-size: 13px; }
</style>
