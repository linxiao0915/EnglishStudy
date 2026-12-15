<script setup lang="ts">
/**
 * 全局 Ctrl+K 极速查词与快速导航命令面板（对标 TypeWords / Anki）。
 * 随时离线查询 77 万词 ECDICT 释义、柯林斯星级、美/英音发音、一键加入 FSRS 生词本，
 * 以及快速直达任意学习模块或切换护眼/暗黑主题。
 */
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api, buildTtsUrl } from '../api/client'
import type { DictionaryLookupResult, ModuleId } from '../types/models'
import type { ActiveView } from './AppSidebar.vue'

const props = defineProps<{
  profileId: string
}>()

const emit = defineEmits<{
  close: []
  navigate: [view: ActiveView]
  selectModule: [mod: ModuleId | 'all']
  updated: []
}>()

const query = ref('')
const inputRef = ref<HTMLInputElement | null>(null)
const lookup = ref<DictionaryLookupResult | null>(null)
const searching = ref(false)
const collectMsg = ref('')
let debounceTimer: number | undefined
let audioEl: HTMLAudioElement | null = null

const QUICK_LINKS: Array<{ label: string; desc: string; icon: string; action: () => void }> = [
  { label: '学习路径总览', desc: '今日学习计划与六大能力总览', icon: '🏠', action: () => emit('selectModule', 'all') },
  { label: 'FSRS 复习中心', desc: '抗遗忘到期词汇主动召回（支持 1-4 快捷键）', icon: '🧠', action: () => emit('navigate', 'review') },
  { label: '我的词书', desc: '自定义词表与 6 模式刷词', icon: '📚', action: () => emit('navigate', 'wordbooks') },
  { label: '我的教材', desc: '外刊 / 电子书 / 原声音频精听库', icon: '📰', action: () => emit('navigate', 'creator') },
  { label: '英语长难句精析', desc: 'spaCy 词法句法树与主干剥离', icon: '🔬', action: () => emit('navigate', 'syntax') },
  { label: '离线写作纠错', desc: 'Harper 语法检查与 SQLite 历史版本', icon: '✍️', action: () => emit('navigate', 'writing') },
  { label: '学习看板', desc: '90 天热力图与记忆成熟度统计', icon: '📊', action: () => emit('navigate', 'stats') },
]

function speak(word: string, accent?: 'us' | 'uk'): void {
  if (!word) return
  audioEl?.pause()
  audioEl = new Audio(buildTtsUrl(word, accent))
  audioEl.play().catch(() => {})
}

async function runLookup(raw: string): Promise<void> {
  const word = raw.trim()
  collectMsg.value = ''
  if (!word || !/^[A-Za-z][A-Za-z' -]{0,40}$/.test(word)) {
    lookup.value = null
    return
  }
  searching.value = true
  try {
    lookup.value = await api.lookupDictionary(word)
  } catch {
    lookup.value = null
  } finally {
    searching.value = false
  }
}

watch(query, (val) => {
  window.clearTimeout(debounceTimer)
  debounceTimer = window.setTimeout(() => void runLookup(val), 180)
})

async function addToFsrs(): Promise<void> {
  if (!lookup.value || !props.profileId) return
  const w = lookup.value.word || lookup.value.query
  const res = await api.collectVocab({
    profile_id: props.profileId,
    word: w,
    phonetic: lookup.value.phonetic || '',
    meaning: lookup.value.meaning || '全局查词收藏',
    lesson_id: 'global-lookup',
    item_id: 'ctrl-k',
    source_sentence: '',
  })
  collectMsg.value = res.created ? `已加入 FSRS 生词本：${w}` : `「${w}」已在生词本中`
  emit('updated')
}

function onKeydown(ev: KeyboardEvent): void {
  if (ev.key === 'Escape') {
    ev.preventDefault()
    emit('close')
  }
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  await nextTick()
  inputRef.value?.focus()
})

onBeforeUnmount(() => {
  window.clearTimeout(debounceTimer)
  window.removeEventListener('keydown', onKeydown)
  audioEl?.pause()
})
</script>

<template>
  <div class="cmd-mask" @click.self="emit('close')">
    <div class="cmd-dialog" role="dialog" aria-label="全局查词与快捷跳转">
      <div class="cmd-input-row">
        <span aria-hidden="true">🔍</span>
        <input
          ref="inputRef"
          v-model="query"
          type="text"
          placeholder="输入英文单词即时离线查词，或点击下方快捷跳转..."
          autocomplete="off"
          spellcheck="false"
        />
        <button type="button" class="esc-btn" @click="emit('close')">Esc</button>
      </div>

      <div v-if="searching" class="cmd-status">正在查询 77 万词本地词典…</div>

      <div v-else-if="lookup" class="dict-res">
        <div class="dict-head">
          <strong>{{ lookup.word || lookup.query }}</strong>
          <span v-if="lookup.phonetic" class="muted">{{ lookup.phonetic }}</span>
          <span v-if="lookup.collins && lookup.collins > 0" class="badge">
            柯林斯 {{ '★'.repeat(lookup.collins) }}
          </span>
          <span v-if="lookup.tag" class="badge">{{ lookup.tag }}</span>
        </div>
        <p v-if="lookup.found" class="dict-meaning">{{ lookup.meaning }}</p>
        <p v-else class="muted">本地词典未收录「{{ lookup.query }}」，仍可发音或加入生词本。</p>
        <p v-if="lookup.definition" class="muted">{{ lookup.definition }}</p>
        <div class="dict-btns">
          <button type="button" @click="speak(lookup.word || lookup.query, 'us')">▶ 美音</button>
          <button type="button" @click="speak(lookup.word || lookup.query, 'uk')">▶ 英音</button>
          <button v-if="profileId" type="button" class="primary" @click="addToFsrs">
            + 加入 FSRS 生词本
          </button>
          <span v-if="collectMsg" class="ok-txt">{{ collectMsg }}</span>
        </div>
      </div>

      <div class="quick-list">
        <div class="ql-title">快捷直达</div>
        <button
          v-for="item in QUICK_LINKS"
          :key="item.label"
          type="button"
          class="ql-row"
          @click="item.action(); emit('close')"
        >
          <span class="ql-ico">{{ item.icon }}</span>
          <span class="ql-body">
            <strong>{{ item.label }}</strong>
            <small>{{ item.desc }}</small>
          </span>
          <span class="ql-arrow">→</span>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.cmd-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  backdrop-filter: blur(4px);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 10vh 16px 16px;
  z-index: 70;
}
.cmd-dialog {
  width: 100%;
  max-width: 580px;
  background: var(--surface-elevated);
  border: 1px solid var(--border-strong);
  border-radius: 16px;
  box-shadow: var(--shadow-md);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}
.cmd-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border);
}
.cmd-input-row input {
  flex: 1;
  border: none;
  background: transparent;
  font-size: 16px;
  color: var(--text);
  outline: none;
}
.esc-btn {
  padding: 3px 8px;
  font-size: 12px;
  color: var(--muted);
}
.cmd-status {
  padding: 12px 16px;
  color: var(--muted);
  font-size: 13px;
}
.dict-res {
  padding: 14px 16px;
  background: var(--primary-soft);
  border-bottom: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.dict-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.dict-head strong {
  font-size: 19px;
}
.dict-meaning {
  margin: 0;
  font-weight: 600;
  color: var(--text);
}
.dict-btns {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 4px;
}
.muted {
  margin: 0;
  font-size: 13px;
  color: var(--muted);
}
.ok-txt {
  font-size: 13px;
  color: var(--success);
  font-weight: 600;
}
.quick-list {
  padding: 10px 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 46vh;
  overflow-y: auto;
}
.ql-title {
  font-size: 11px;
  font-weight: 700;
  color: var(--muted);
  padding: 2px 10px 6px;
}
.ql-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  border: none;
  background: transparent;
  padding: 8px 10px;
  text-align: left;
}
.ql-row:hover {
  background: var(--surface-hover);
}
.ql-ico {
  font-size: 18px;
}
.ql-body {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.ql-body small {
  font-size: 12px;
  color: var(--muted);
}
.ql-arrow {
  color: var(--muted);
}
</style>
