<script setup lang="ts">
/**
 * 音标与自然拼读专职学习组件。
 * 展示音标符号、音素彩色拆解、发音口型要领、例词表，并结合单句重播与录音跟读。
 */
import { computed, onBeforeUnmount } from 'vue'
import { buildPackAssetUrl, buildTtsUrl } from '../api/client'
import type { LessonItem, PhonicsExample, VocabAnnotation } from '../types/models'
import AudioPlayer from './AudioPlayer.vue'
import VoiceRecorder from './VoiceRecorder.vue'

const props = defineProps<{
  item: LessonItem
  profileId: string
  lessonId: string
  packDir: string
  completed: boolean
}>()

const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
  collectVocab: [vocab: VocabAnnotation]
}>()

const phonicsExamples = computed(() => (props.item.examples || []) as PhonicsExample[])
const audioSrc = computed(() => {
  if (props.item.audio) return buildPackAssetUrl(props.packDir, props.item.audio)
  if (props.item.tts_text) return buildTtsUrl(props.item.tts_text)
  return ''
})

let ttsPlayer: HTMLAudioElement | null = null
onBeforeUnmount(() => ttsPlayer?.pause())

/** 点击音素或例词时即时离线发音（纯英文字母/单词由本地神经网络 TTS 朗读）。 */
function speak(text: string): void {
  const word = (text || '').trim()
  if (!word) return
  ttsPlayer?.pause()
  ttsPlayer = new Audio(buildTtsUrl(word))
  ttsPlayer.play().catch(() => {
    // 忽略浏览器自动播放策略限制
  })
}
</script>

<template>
  <div class="phonics-box">
    <p class="prompt">{{ item.prompt }}</p>

    <div class="hero-card">
      <div class="symbol">{{ item.symbol }}</div>
      <div class="rule-meta">
        <div class="rule-title">{{ item.rule_title }}</div>
        <p class="mouth-tip">{{ item.mouth_tip }}</p>
      </div>
    </div>

    <div v-if="item.segments && item.segments.length > 0" class="segment-row">
      <button
        v-for="(seg, idx) in item.segments"
        :key="idx"
        type="button"
        class="seg-chip"
        :class="{ highlight: idx === item.highlight_index }"
        :title="`点击听「${seg}」的发音`"
        @click="speak(seg)"
      >
        {{ seg }}
      </button>
    </div>

    <div v-if="phonicsExamples.length > 0" class="example-grid">
      <button
        v-for="ex in phonicsExamples"
        :key="ex.word"
        type="button"
        class="example-card"
        :title="`点击听「${ex.word}」的发音`"
        @click="speak(ex.word)"
      >
        <div class="ex-word">🔊 {{ ex.word }}</div>
        <div class="ex-ipa">{{ ex.phonetic }}</div>
        <div class="ex-cn">{{ ex.meaning }}</div>
      </button>
    </div>

    <AudioPlayer
      v-if="audioSrc"
      :src="audioSrc"
      label="播放示范音"
    />

    <VoiceRecorder
      :profile-id="profileId"
      :lesson-id="lessonId"
      :item-id="item.id"
      @recorded="() => emit('complete', { practiced: true })"
    />

    <div class="actions">
      <button
        v-for="v in item.vocab || []"
        :key="v.word"
        type="button"
        @click="emit('collectVocab', v)"
      >
        + 收藏例词 {{ v.word }}
      </button>
      <button type="button" class="primary" @click="emit('complete', { practiced: true })">
        {{ completed ? '已完成本音标练习' : '标记本音标已掌握' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.phonics-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.prompt {
  margin: 0;
  font-weight: 600;
}
.hero-card {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
  background: var(--primary-soft);
  border: 1px solid var(--primary);
  border-radius: 10px;
  padding: 14px;
}
.symbol {
  font-size: 28px;
  font-weight: 800;
  color: var(--primary-ink);
  min-width: 110px;
}
.rule-title {
  font-weight: 700;
  margin-bottom: 4px;
}
.mouth-tip {
  margin: 0;
  font-size: 14px;
  color: var(--text-secondary);
}
.segment-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.seg-chip {
  padding: 6px 12px;
  border-radius: 8px;
  background: var(--surface-subtle);
  border: 1px solid transparent;
  font-size: 18px;
  font-weight: 700;
  cursor: pointer;
  font-family: inherit;
}
.seg-chip:hover {
  background: var(--primary-soft);
  color: var(--primary-ink);
}
.seg-chip.highlight {
  background: var(--warning-soft);
  color: var(--warning);
  border: 1px solid var(--warning);
}
.example-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
}
.example-card {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px;
  text-align: left;
  cursor: pointer;
  font-family: inherit;
  display: block;
  color: inherit;
}
.example-card:hover {
  background: var(--primary-soft);
  border-color: var(--primary);
}
.ex-word {
  font-weight: 700;
}
.ex-ipa,
.ex-cn {
  font-size: 13px;
  color: var(--muted);
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
