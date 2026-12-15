<script setup lang="ts">
/**
 * FSRS 目标记忆保留率与每日复习上限设置面板（从 ReviewView 抽离的独立子组件）。
 */
import { onMounted, ref, watch } from 'vue'
import { api } from '../api/client'

const props = defineProps<{
  profileId: string
}>()

const retention = ref(0.9)
const dailyLimit = ref(100)
const msg = ref('')

async function loadPrefs(): Promise<void> {
  if (!props.profileId) return
  try {
    const prefs = await api.getFsrsPrefs(props.profileId)
    retention.value = prefs.desired_retention
    dailyLimit.value = prefs.daily_review_limit
  } catch {
    // 保持默认值
  }
}

async function savePrefs(): Promise<void> {
  msg.value = ''
  try {
    const res = await api.setFsrsPrefs({
      profile_id: props.profileId,
      desired_retention: retention.value,
      daily_review_limit: dailyLimit.value,
    })
    retention.value = res.desired_retention
    dailyLimit.value = res.daily_review_limit
    msg.value = '已保存 FSRS 设置，后续复习将按新目标保留率排期。'
  } catch (err) {
    msg.value = err instanceof Error ? err.message : '保存设置失败'
  }
}

onMounted(loadPrefs)
watch(() => props.profileId, loadPrefs)
</script>

<template>
  <div class="prefs-box">
    <label>
      目标记忆保留率（{{ Math.round(retention * 100) }}%）：
      <input v-model.number="retention" type="range" min="0.75" max="0.95" step="0.01" />
    </label>
    <label>
      每日复习上限：
      <input v-model.number="dailyLimit" type="number" min="5" max="1000" step="5" class="limit-input" /> 词
    </label>
    <button type="button" class="primary" @click="savePrefs">保存设置</button>
    <span v-if="msg" class="ok-msg">{{ msg }}</span>
  </div>
</template>

<style scoped>
.prefs-box {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  font-size: 13px;
}
.limit-input {
  width: 72px;
  padding: 4px 6px;
  border-radius: 6px;
  border: 1px solid var(--border);
}
.ok-msg {
  color: var(--success);
  font-weight: 600;
}
</style>
