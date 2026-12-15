<script setup lang="ts">
/**
 * 沉浸式任意词点击即查即收组件（融合 77 万词 ECDICT 柯林斯星级/牛津3000 + 词形还原熟悉度染色）。
 * 对标开源项目 skywind3000/ECDICT、Lute-v3 与 Read Frog：
 * - 生词本收了原形（city）即可高亮文中复数/过去式/分词（cities/studied）；
 * - 五级熟悉度染色：熟词（置灰）/ 已掌握（绿）/ 在学（琥珀）/ 本课重点词（蓝）/ 未见（默认）；
 * - 支持一键「标为熟词」与当前句已知词覆盖率。
 */
import { computed, onBeforeUnmount, ref } from 'vue'
import { api, buildTtsUrl, getAutoSpeak } from '../api/client'
import type { DictionaryLookupResult, VocabAnnotation } from '../types/models'
import { CORE_FUNCTION_WORDS, candidateLemmas, classifyWordFamiliarity } from '../utils/wordStem'
import type { WordFamiliarity } from '../utils/wordStem'

const props = defineProps<{
  text: string
  keyWords?: VocabAnnotation[]
  savedWords?: string[]
  knownWords?: string[]
  masteredWords?: string[]
  profileId?: string
}>()

const emit = defineEmits<{
  collectVocab: [vocab: VocabAnnotation]
  updated: []
}>()

const lookupState = ref<DictionaryLookupResult | null>(null)
let ttsPlayer: HTMLAudioElement | null = null
onBeforeUnmount(() => ttsPlayer?.pause())

// 重点词也按词形还原建立索引，使生词本/词典能命中文中变形词。
const keyWordMap = computed(() => {
  const map = new Map<string, VocabAnnotation>()
  for (const kw of props.keyWords || []) {
    for (const c of candidateLemmas(kw.word)) {
      if (!map.has(c)) map.set(c, kw)
    }
  }
  return map
})

const knownSet = computed(() => new Set((props.knownWords || []).map((w) => w.toLowerCase())))
const masteredSet = computed(() => new Set((props.masteredWords || []).map((w) => w.toLowerCase())))
const learningSet = computed(() => new Set((props.savedWords || []).map((w) => w.toLowerCase())))

const tokens = computed(() => {
  const parts = (props.text || '').split(/([A-Za-z][A-Za-z'-]*)/g)
  return parts
    .filter((p) => p.length > 0)
    .map((part) => {
      const isWord = /^[A-Za-z][A-Za-z'-]*$/.test(part)
      if (!isWord) return { raw: part, isWord, familiarity: 'unseen' as WordFamiliarity, kw: undefined }
      const low = part.toLowerCase()
      const kw = keyWordMap.value.get(low)
      const familiarity = classifyWordFamiliarity(low, {
        knownSet: knownSet.value,
        masteredSet: masteredSet.value,
        learningSet: learningSet.value,
        keyWordMap: keyWordMap.value,
      })
      return { raw: part, isWord, familiarity, kw }
    })
})

const coverage = computed(() => {
  const contentWords = tokens.value.filter((t) => t.isWord && !CORE_FUNCTION_WORDS.has(t.raw.toLowerCase()))
  if (contentWords.length === 0) return null
  const familiar = contentWords.filter((t) =>
    t.familiarity === 'known' || t.familiarity === 'mastered' || t.familiarity === 'learning',
  ).length
  return { familiar, total: contentWords.length, percent: Math.round((familiar / contentWords.length) * 100) }
})

const currentWord = computed(() => {
  const cur = lookupState.value
  return cur ? (cur.word || cur.query || '') : ''
})

const isCurrentKnown = computed(() => {
  const w = currentWord.value.toLowerCase()
  if (!w) return false
  return candidateLemmas(w).some((c) => knownSet.value.has(c))
})

function famClass(f: WordFamiliarity): string {
  if (f === 'known') return 'known'
  if (f === 'mastered') return 'mastered'
  if (f === 'learning') return 'notebook'
  if (f === 'keyword') return 'highlight'
  return ''
}

function famTitle(f: WordFamiliarity): string {
  if (f === 'known') return '✓ 已标为熟词（点击可查看或取消熟词标记）'
  if (f === 'mastered') return '已掌握词（FSRS 长期记忆）'
  if (f === 'learning') return '★ 您生词本中的在学词汇（点击查看释义）'
  if (f === 'keyword') return '本课重点词'
  return getAutoSpeak() ? '点击查词并朗读' : '点击查看词典释义'
}

function speakWord(word: string, accent?: 'us' | 'uk'): void {
  if (!word) return
  if (ttsPlayer) ttsPlayer.pause()
  ttsPlayer = new Audio(buildTtsUrl(word, accent))
  ttsPlayer.play().catch(() => {
    // 忽略浏览器自动播放策略限制
  })
}

async function onTapWord(raw: string, kw?: VocabAnnotation): Promise<void> {
  if (getAutoSpeak()) {
    speakWord(raw)
  }
  const dictRes = await api.lookupDictionary(raw)
  if (dictRes.found) {
    lookupState.value = dictRes
    return
  }
  if (kw) {
    lookupState.value = {
      found: true,
      query: raw,
      word: kw.word,
      phonetic: kw.phonetic,
      meaning: kw.meaning,
      tag: '本课重点词',
    }
    return
  }
  lookupState.value = dictRes
}

function collectCurrent(): void {
  const cur = lookupState.value
  if (!cur) return
  emit('collectVocab', {
    word: cur.word || cur.query,
    phonetic: cur.phonetic || '',
    meaning: cur.meaning || '待补充释义（阅读划词收集）',
    source_sentence: props.text,
  })
}

async function toggleKnown(): Promise<void> {
  if (!props.profileId || !currentWord.value) return
  const next = !isCurrentKnown.value
  await api.setKnownWord({ profile_id: props.profileId, word: currentWord.value, known: next })
  emit('updated')
}
</script>

<template>
  <div class="tap-wrap">
    <p class="tap-line">
      <template v-for="(tok, idx) in tokens" :key="idx">
        <button
          v-if="tok.isWord"
          type="button"
          class="word-btn"
          :class="famClass(tok.familiarity)"
          :title="famTitle(tok.familiarity)"
          @click="onTapWord(tok.raw, tok.kw)"
        >
          {{ tok.raw }}
        </button>
        <span v-else>{{ tok.raw }}</span>
      </template>
    </p>

    <div v-if="coverage" class="coverage-line">
      已知词覆盖率 {{ coverage.percent }}%（{{ coverage.familiar }}/{{ coverage.total }} 实词）
    </div>

    <Teleport to="body">
      <div v-if="lookupState" class="dict-dock" role="dialog" aria-label="离线词典释义">
        <div class="dict-top">
          <div class="dict-meta">
            <strong>{{ lookupState.word || lookupState.query }}</strong>
            <span
              v-if="lookupState.word && lookupState.query.toLowerCase() !== lookupState.word.toLowerCase()"
              class="lemma-hint"
            >
              （原词形：{{ lookupState.query }}）
            </span>
            <span v-if="lookupState.phonetic" class="phonetic">{{ lookupState.phonetic }}</span>
            <span v-if="lookupState.collins && lookupState.collins > 0" class="star-pill">
              柯林斯 {{ '★'.repeat(lookupState.collins) }}
            </span>
            <span v-if="lookupState.oxford" class="oxford-pill">牛津3000核心</span>
            <span v-if="lookupState.tag" class="badge">{{ lookupState.tag }}</span>
          </div>
          <button type="button" class="close-mini" @click="lookupState = null">✕ 关闭</button>
        </div>

        <div v-if="lookupState.found" class="meaning">{{ lookupState.meaning }}</div>
        <div v-if="lookupState.definition" class="en-def">英释：{{ lookupState.definition }}</div>
        <div v-if="!lookupState.found" class="muted">
          离线词典未命中「{{ lookupState.query }}」，仍可发音或加入生词本。
        </div>

        <div class="dict-actions">
          <button type="button" @click="speakWord(lookupState.word || lookupState.query, 'us')">
            ▶ 美音
          </button>
          <button type="button" @click="speakWord(lookupState.word || lookupState.query, 'uk')">
            ▶ 英音
          </button>
          <button type="button" class="primary" @click="collectCurrent">+ 加入 FSRS 生词本</button>
          <button
            v-if="profileId"
            type="button"
            :class="isCurrentKnown ? '' : 'known-btn'"
            @click="toggleKnown"
          >
            {{ isCurrentKnown ? '↺ 取消熟词标记' : '✓ 标为熟词（不再提示）' }}
          </button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.tap-wrap { display: flex; flex-direction: column; gap: 6px; max-width: 76ch; }
.tap-line { margin: 0; font-family: var(--reading-font); font-size: 18px; line-height: 1.92; letter-spacing: 0.01em; }
.word-btn {
  border: none;
  background: transparent;
  padding: 1px 3px;
  border-radius: 5px;
  font: inherit;
  color: inherit;
  cursor: pointer;
  border-bottom: 1px dotted var(--muted);
}
.word-btn:hover,
.word-btn.active { background: var(--primary-soft); color: var(--primary-ink); }
.word-btn.highlight {
  background: var(--primary-soft);
  color: var(--primary-ink);
  font-weight: 600;
  border-bottom: 2px solid var(--primary);
}
.word-btn.notebook {
  background: var(--warning-soft);
  color: var(--warning);
  font-weight: 700;
  border-bottom: 2px solid var(--warning);
}
.word-btn.mastered {
  background: var(--success-soft);
  color: var(--success);
  font-weight: 600;
  border-bottom: 2px solid var(--success);
}
.word-btn.known {
  color: var(--muted);
  border-bottom: 1px dotted var(--border-strong);
}
.dict-dock {
  position: fixed;
  left: 50%;
  bottom: 20px;
  transform: translateX(-50%);
  width: min(640px, calc(100vw - 28px));
  background: var(--surface-elevated);
  border: 1px solid var(--primary);
  border-radius: 14px;
  padding: 14px 16px;
  box-shadow: var(--shadow-md);
  display: flex;
  flex-direction: column;
  gap: 7px;
  z-index: 55;
}
@media (max-width: 880px) {
  .dict-dock { bottom: 68px; }
}
.dict-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }
.dict-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.phonetic, .lemma-hint, .muted, .en-def { color: var(--muted); font-size: 13px; }
.star-pill { background: var(--warning-soft); color: var(--warning); font-size: 12px; font-weight: 700; padding: 1px 8px; border-radius: 999px; }
.oxford-pill { background: var(--success-soft); color: var(--success); font-size: 12px; font-weight: 700; padding: 1px 8px; border-radius: 999px; }
.meaning { font-weight: 600; color: var(--primary-ink); }
.dict-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.close-mini { padding: 2px 8px; font-size: 12px; }
.coverage-line { font-size: 12px; color: var(--muted); }
.known-btn { background: var(--surface-subtle); border-color: var(--border-strong); color: var(--text-secondary); }
</style>
