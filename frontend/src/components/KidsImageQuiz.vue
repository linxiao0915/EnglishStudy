<script setup lang="ts">
/**
 * 少儿启蒙听音选图组件。
 * 选择正确后触发单题原子完成提交，并支持收藏对应词汇。
 */
import { ref } from 'vue'
import { buildPackAssetUrl } from '../api/client'
import type { LessonItem, VocabAnnotation } from '../types/models'
import AudioPlayer from './AudioPlayer.vue'

const props = defineProps<{
  item: LessonItem
  packDir: string
  completed: boolean
}>()

const emit = defineEmits<{
  complete: [answer: Record<string, unknown>]
  collectVocab: [vocab: VocabAnnotation]
}>()

const selectedId = ref<string>('')
const feedback = ref<string>('')
const isCorrect = ref<boolean>(false)

function chooseOption(optionId: string): void {
  selectedId.value = optionId
  if (optionId === props.item.correct_option) {
    isCorrect.value = true
    feedback.value = '回答正确！已记录本题完成进度。'
    emit('complete', { selected: optionId, correct: true })
  } else {
    isCorrect.value = false
    feedback.value = '再听一遍试试看～'
  }
}
</script>

<template>
  <div class="quiz-box">
    <p class="prompt">{{ item.prompt }}</p>
    <AudioPlayer v-if="item.audio" :src="buildPackAssetUrl(packDir, item.audio)" label="播放提示音" />

    <div class="option-grid">
      <button
        v-for="opt in item.options || []"
        :key="opt.id"
        type="button"
        class="option-card"
        :class="{
          selected: selectedId === opt.id,
          right: isCorrect && selectedId === opt.id,
        }"
        @click="chooseOption(opt.id)"
      >
        <img v-if="opt.image" :src="buildPackAssetUrl(packDir, opt.image)" :alt="opt.label || opt.id" class="option-img" />
        <div class="option-word">{{ opt.label || opt.text }}</div>
        <div class="option-cn">{{ opt.meaning }}</div>
      </button>
    </div>

    <div v-if="feedback" :class="isCorrect ? 'ok-msg' : 'warn-msg'">{{ feedback }}</div>

    <div v-if="item.vocab && item.vocab.length > 0" class="vocab-bar">
      <button
        v-for="v in item.vocab"
        :key="v.word"
        type="button"
        @click="emit('collectVocab', v)"
      >
        + 收藏生词 {{ v.word }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.quiz-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.prompt {
  margin: 0;
  font-weight: 600;
}
.option-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
  gap: 12px;
}
.option-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px;
}
.option-card.selected {
  border-color: var(--primary);
  background: var(--primary-soft);
}
.option-card.right {
  border-color: var(--success);
  background: var(--success-soft);
}
.option-img {
  width: 100%;
  max-width: 120px;
  height: auto;
  border-radius: 8px;
}
.option-word {
  font-weight: 600;
}
.option-cn {
  font-size: 13px;
  color: var(--muted);
}
.ok-msg {
  color: var(--success);
  font-weight: 600;
}
.warn-msg {
  color: var(--warning);
}
.vocab-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
