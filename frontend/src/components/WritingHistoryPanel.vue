<script setup lang="ts">
/**
 * 作文历史版本对照与一键恢复子组件（从 WritingView 抽离）。
 */
import { computed, ref, watch } from 'vue'

export interface EssayVersionItem {
  text: string
  at: number
}

const props = defineProps<{
  versions: EssayVersionItem[]
  currentText: string
}>()

const emit = defineEmits<{
  restore: [version: EssayVersionItem]
}>()

const compareIndex = ref(0)
watch(() => props.versions.length, () => {
  compareIndex.value = 0
})

const compared = computed(() => props.versions[compareIndex.value])
</script>

<template>
  <details v-if="versions.length" class="history-box">
    <summary>历史对照 · {{ versions.length }} 个版本（已持久化至 SQLite）</summary>
    <div class="h-row">
      <select v-model="compareIndex" aria-label="选择历史版本">
        <option v-for="(v, index) in versions" :key="index" :value="index">
          第 {{ versions.length - index }} 版 · {{ new Date(v.at).toLocaleString('zh-CN') }}
        </option>
      </select>
      <button
        type="button"
        :disabled="!compared || compared.text === currentText"
        @click="compared && emit('restore', compared)"
      >
        恢复此版本
      </button>
    </div>
    <div class="comparison">
      <div>
        <strong>历史版本</strong>
        <p>{{ compared?.text }}</p>
      </div>
      <div>
        <strong>当前草稿</strong>
        <p>{{ currentText || '空白' }}</p>
      </div>
    </div>
  </details>
</template>

<style scoped>
.history-box {
  margin-top: 12px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 14px;
}
.history-box summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--primary-ink);
}
.h-row {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.h-row select {
  max-width: 100%;
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
}
.comparison {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr));
  gap: 12px;
}
.comparison p {
  margin: 6px 0 0;
  white-space: pre-wrap;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--text-secondary);
}
</style>
