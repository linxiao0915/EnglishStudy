<script setup lang="ts">
/**
 * 分级词书专职学习与拼写检验组件。
 * 支持基础词条（四六级/托福批量词库）及 PEP 精讲扩展字段（词性、多例句点读、记忆点、词根词缀、搭配、词形、文化与双语小故事）。
 */
import { computed, ref, onUnmounted } from 'vue'
import { buildPackAssetUrl, buildTtsUrl, getAutoSpeak } from '../api/client'
import type { LessonItem, VocabAnnotation } from '../types/models'
import { annotation, examples } from './vocabulary'
import AudioPlayer from './AudioPlayer.vue'
import QwertyTypingBox from './QwertyTypingBox.vue'

const props = defineProps<{
  item: LessonItem
  packDir: string
  completed: boolean
  savedWords?: string[]
  immersive?: boolean
}>()

/** 该词是否已在当前档案生词本（在学词）。 */
const inNotebook = computed(() =>
  (props.savedWords || []).some((w) => w.toLowerCase() === (props.item.word || '').toLowerCase()),
)
const dictInfo = computed(() => props.item.study)
const pairs = computed(() => examples(props.item))
const target = computed(() => props.item.word || '')
const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
  collectVocab: [vocab: VocabAnnotation]
}>()

const spellingMistakes = ref(0)
const spelling = ref('')
const hideWord = ref(false)
const drillMode = ref<'qwerty' | 'input'>('qwerty')
const feedback = ref<{ ok: boolean; text: string } | null>(null)
let quickAudio: HTMLAudioElement | null = null

onUnmounted(() => quickAudio?.pause())

const audioSrc = computed(() => {
  if (props.item.audio) return buildPackAssetUrl(props.packDir, props.item.audio)
  const text = props.item.word || props.item.tts_text || ''
  return text ? buildTtsUrl(text) : ''
})

const hasRichDetail = computed(() =>
  Boolean(
    props.item.root ||
      props.item.affix ||
      props.item.colloc?.length ||
      props.item.forms?.length ||
      props.item.culture ||
      props.item.story,
  ),
)

function speakSentence(text: string, accent?: 'uk' | 'us'): void {
  if (!text) return
  if (quickAudio) {
    quickAudio.pause()
  }
  quickAudio = new Audio(buildTtsUrl(text, accent))
  quickAudio.play().catch(() => {
    // 忽略浏览器自动播放限制
  })
}

function checkSpelling(): void {
  const expected = (props.item.word || '').trim().toLowerCase()
  const actual = spelling.value.trim().toLowerCase()
  if (!actual) {
    feedback.value = { ok: false, text: '请输入单词拼写后再核对。' }
    return
  }
  if (actual === expected) {
    feedback.value = { ok: true, text: '拼写正确！已记录本词完成进度。' }
    emit('complete', { word: props.item.word, spelled: true, mistakes: spellingMistakes.value })
    spellingMistakes.value = 0
  } else {
    spellingMistakes.value++
    feedback.value = { ok: false, text: `拼写有误，正确拼写为：${props.item.word}` }
  }
}

function onQwertyCompleted(stats: { accuracy: number; mistakes: number }): void {
  feedback.value = {
    ok: true,
    text: `跟打通关！准确率 ${stats.accuracy}%（失误 ${stats.mistakes} 次），已自动记录本词进度。`,
  }
  if (getAutoSpeak() && props.item.word && !props.immersive) {
    speakSentence(props.item.word)
  }
  emit('complete', { word: props.item.word, spelled: true, mode: 'qwerty', ...stats })
}

function addToReview(): void {
  if (!props.item.word || !props.item.meaning) return
  emit('collectVocab', annotation(props.item))
}
</script>

<template>
  <div class="vocab-box" :class="{ immersive }">
    <p v-if="!immersive" class="prompt">{{ item.prompt }}</p>

    <div class="word-panel">
      <div class="word-head">
        <span class="word-text" :class="{ saved: inNotebook }">{{ hideWord ? '••••••••' : item.word }}</span>
        <span v-if="!dictInfo?.atlas" class="phonetic">{{ item.phonetic }}</span>
        <button class="mini-play" @click="speakSentence(target, 'uk')">▶ 英音 {{ dictInfo?.uk }}</button>
        <button class="mini-play" @click="speakSentence(target, 'us')">▶ 美音 {{ dictInfo?.us }}</button>
        <span v-if="dictInfo?.level" class="nb-tag exam">{{ dictInfo.level }}</span>
        <span v-if="item.pos" class="pos-tag">{{ item.pos }}</span>
        <span v-if="item.core" class="core-tag">精讲</span>
        <span v-if="inNotebook" class="nb-tag">★ 在学生词</span>
        <span v-if="dictInfo?.collins" class="nb-tag star">柯林斯 {{ '★'.repeat(dictInfo.collins) }}</span>
        <span v-if="dictInfo && dictInfo.tag" class="nb-tag exam">{{ dictInfo.tag }}</span>
        <button type="button" @click="hideWord = !hideWord">
          {{ hideWord ? '显示单词' : '遮盖默写' }}
        </button>
      </div>
      <div class="meaning">{{ item.meaning }}</div>
      <div v-if="!immersive && dictInfo?.tag?.includes('雅思')" class="tip-box">
        雅思听写练习 · 切到英音，遮盖单词后听写，再核对拼写。
      </div>

      <details v-if="immersive && !hideWord" class="rich-details">
        <summary>查看例句与搭配</summary>
        <div v-for="pair in pairs" :key="pair[0]" class="example-en">
          <button type="button" class="mini-play" @click="speakSentence(pair[0])">▶</button>
          {{ pair[0] }}<div class="example-cn">{{ pair[1] }}</div>
        </div>
        <span v-for="phrase in dictInfo?.phrases" :key="phrase" class="chip">{{ phrase }}</span>
        <p v-if="!pairs.length && !dictInfo?.phrases?.length">此词还没有例句或搭配。</p>
      </details>
      <template v-if="!hideWord && !immersive">
      <img v-if="dictInfo?.image" :src="dictInfo.image" loading="lazy" class="atlas-img" :alt="target + ' 情境图'" />
      <ul v-if="pairs.length" class="ex-list">
        <li v-for="(pair, idx) in pairs" :key="idx" class="ex-row">
          <button type="button" class="mini-play" title="朗读例句" @click="speakSentence(pair[0])">
            ▶
          </button>
          <div>
            <div class="example-en">{{ pair[0] }}</div>
            <div class="example-cn">{{ pair[1] }}</div>
          </div>
        </li>
      </ul>
      <template v-else>
        <div v-if="item.example" class="example-en">英英释义 · {{ item.example }}</div>
      </template>

      <template v-if="dictInfo?.atlas">
        <div><span v-for="phrase in dictInfo.phrases" :key="phrase" class="chip">{{ phrase }}</span></div>
        <details class="rich-details">
          <summary>词族、近反义词与用法</summary>
          <p v-if="dictInfo.tip">{{ dictInfo.tip }}</p>
          <p v-if="dictInfo.family?.length">词族 · {{ dictInfo.family.join(' / ') }}</p>
          <p v-if="dictInfo.synonyms?.length">近义词 · {{ dictInfo.synonyms.join(' / ') }}</p>
          <p v-if="dictInfo.antonyms?.length">反义词 · {{ dictInfo.antonyms.join(' / ') }}</p>
        </details>
      </template>
      <div v-if="item.tip" class="tip-box">
        <strong>记忆点：</strong>{{ item.tip }}
      </div>

      <details v-if="hasRichDetail" class="rich-details">
        <summary>展开深度精讲（词根 · 搭配 · 词形 · 文化 · 双语小故事）</summary>
        <div v-if="item.root" class="detail-sect">
          <strong>词根词源：</strong>{{ item.root }}
        </div>
        <div v-if="item.affix" class="detail-sect">
          <strong>词缀 / 同族词：</strong>{{ item.affix }}
        </div>
        <div v-if="item.colloc && item.colloc.length > 0" class="detail-sect">
          <strong>固定搭配：</strong>
          <span v-for="(c, i) in item.colloc" :key="i" class="chip">{{ c[0] }}（{{ c[1] }}）</span>
        </div>
        <div v-if="item.forms && item.forms.length > 0" class="detail-sect">
          <strong>词形变化：</strong>
          <span v-for="(f, i) in item.forms" :key="i" class="chip">
            {{ f[0] }}：{{ f[1] }}<template v-if="f[2]">（{{ f[2] }}）</template>
          </span>
        </div>
        <div v-if="item.culture" class="detail-sect">
          <strong>文化背景：</strong>{{ item.culture }}
        </div>
        <div v-if="item.story" class="story-box">
          <div class="story-head">
            <strong>双语小故事</strong>
            <button type="button" class="mini-play" @click="speakSentence(item.story[0])">
              ▶ 朗读故事
            </button>
          </div>
          <div class="story-en">{{ item.story[0] }}</div>
          <div class="story-cn">{{ item.story[1] }}</div>
        </div>
      </details>
      </template>
      <small v-if="dictInfo?.atlas" class="credit">
        <a href="https://github.com/designfuchen/word-atlas" target="_blank" rel="noopener">Word Atlas contributors</a> ·
        <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a> · AI 生成，节选排版
      </small>
    </div>

    <AudioPlayer v-if="audioSrc && !immersive" :src="audioSrc" label="听单词发音" />

    <div class="mode-bar">
      <button
        type="button"
        :class="{ primary: drillMode === 'qwerty' }"
        @click="drillMode = 'qwerty'"
      >
        跟打防错模式（Qwerty）
      </button>
      <button
        type="button"
        :class="{ primary: drillMode === 'input' }"
        @click="drillMode = 'input'"
      >
        标准拼写模式
      </button>
      <button type="button" @click="addToReview">+ 加入复习队列（FSRS）</button>
    </div>

    <QwertyTypingBox
      v-if="drillMode === 'qwerty' && item.word"
      :target-word="item.word"
      :autofocus="immersive"
      :hide-word="hideWord"
      :completed="completed"
      @completed="onQwertyCompleted"
    />

    <div v-else class="spell-row">
      <input
        v-model="spelling"
        type="text"
        class="spell-input"
        placeholder="输入英文拼写并按回车核对..."
        @keyup.enter="checkSpelling"
      />
      <button type="button" class="primary" @click="checkSpelling">核对拼写</button>
    </div>

    <div v-if="feedback" :class="feedback.ok ? 'ok-msg' : 'warn-msg'">
      {{ feedback.text }}
    </div>
  </div>
</template>

<style scoped>
.atlas-img { float: right; width: min(32%, 125px); border-radius: 12px; margin: 0 0 8px 12px; }
.credit { color: var(--muted); font-size: 11px; clear: both; }
.credit a { color: inherit; }
.vocab-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.prompt {
  margin: 0;
  font-weight: 600;
}
.word-panel {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.word-head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.immersive .word-head { justify-content:center; }
.immersive .word-text { width:100%; text-align:center; font-size:32px; }
.immersive .meaning { text-align:center; }
.word-text.saved { background: var(--warning-soft); color: var(--warning); border-radius: 4px; }
.word-text {
  font-size: 24px;
  font-weight: 800;
  color: var(--text);
}
.phonetic {
  color: var(--muted);
}
.pos-tag {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--warning-soft);
  color: var(--warning);
}
.core-tag {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--warning-fill);
  color:var(--on-action);
  font-weight: 700;
}
.nb-tag {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--warning-soft);
  color: var(--warning);
  font-weight: 700;
}
.nb-tag.star { background: var(--orange-soft); color: var(--orange); }
.nb-tag.exam { background: var(--primary-soft); color: var(--primary-ink); }
.meaning {
  font-weight: 600;
  color: var(--primary-ink);
}
.ex-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ex-row {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}
.mini-play {
  padding: 2px 8px;
  font-size: 12px;
  background: var(--primary-soft);
  border-color: transparent;
  color: var(--primary-ink);
}
.example-en {
  font-size: 15px;
}
.example-cn {
  font-size: 13px;
  color: var(--muted);
}
.tip-box {
  background: var(--warning-soft);
  border: 1px solid var(--warning);
  color: var(--warning);
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
}
.rich-details {
  border-top: 1px dashed var(--border);
  padding-top: 8px;
  font-size: 13.5px;
}
.rich-details summary {
  cursor: pointer;
  color: var(--primary-ink);
  font-weight: 600;
}
.detail-sect {
  margin-top: 8px;
  color: var(--text-secondary);
}
.chip {
  display: inline-block;
  margin: 3px 6px 0 0;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--primary-soft);
  color: var(--primary-ink);
  font-size: 12.5px;
}
.story-box {
  margin-top: 10px;
  background: var(--primary-soft);
  border-left: 3px solid var(--primary);
  border-radius: 8px;
  padding: 10px 12px;
}
.story-head {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-bottom: 6px;
}
.story-en {
  font-size: 14px;
}
.story-cn {
  margin-top: 4px;
  font-size: 13px;
  color: var(--muted);
}
.mode-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.spell-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.spell-input {
  flex: 1;
  min-width: 200px;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.ok-msg {
  color: var(--success);
  font-weight: 600;
}
.warn-msg {
  color: var(--warning);
}
</style>
