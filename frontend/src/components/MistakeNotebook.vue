<script setup lang="ts">
/**
 * 客观题错题本集训组件（覆盖语法专题、阅读理解与四六级 15 选 10 选词填空）。
 * 自动聚合当前档案最近一次作答仍有错误的题目，支持按模块筛选、一键直达重刷，答对后自动移出错题本。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api/client'
import type { ModuleId } from '../types/models'

interface MistakeRow {
  lesson_id: string
  item_id: string
  title: string
  module: ModuleId
}

const props = defineProps<{
  profileId: string
}>()

const emit = defineEmits<{
  retry: [lessonId: string, itemId: string]
}>()

const loading = ref(false)
const items = ref<MistakeRow[]>([])
const filterMod = ref<'all' | 'grammar' | 'reading'>('all')

const filtered = computed(() =>
  filterMod.value === 'all' ? items.value : items.value.filter((i) => i.module === filterMod.value),
)

async function loadMistakes(): Promise<void> {
  if (!props.profileId) return
  loading.value = true
  try {
    const overview = await api.getStatsOverview(props.profileId)
    items.value = overview.retries || []
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

onMounted(loadMistakes)
watch(() => props.profileId, loadMistakes)
</script>

<template>
  <section class="card mistake-box">
    <div class="m-head">
      <div>
        <h3>🎯 客观题错题本集训（待攻克 {{ items.length }} 题）</h3>
        <p class="muted">汇总语法专题、仔细阅读与 15 选 10 选词填空中的错题；重刷全对后自动移出本列表。</p>
      </div>
      <div class="m-tabs">
        <button type="button" :class="{ primary: filterMod === 'all' }" @click="filterMod = 'all'">
          全部 ({{ items.length }})
        </button>
        <button type="button" :class="{ primary: filterMod === 'grammar' }" @click="filterMod = 'grammar'">
          语法 ({{ items.filter((i) => i.module === 'grammar').length }})
        </button>
        <button type="button" :class="{ primary: filterMod === 'reading' }" @click="filterMod = 'reading'">
          阅读 / 15选10 ({{ items.filter((i) => i.module === 'reading').length }})
        </button>
      </div>
    </div>

    <p v-if="loading" class="muted">正在加载错题记录…</p>
    <p v-else-if="!filtered.length" class="muted">太棒了！当前筛选下没有待攻克的客观错题。</p>
    <div v-else class="m-list">
      <div v-for="m in filtered" :key="`${m.lesson_id}:${m.item_id}`" class="m-row">
        <div>
          <span class="badge">{{ m.module === 'grammar' ? '语法' : '阅读 / 完形' }}</span>
          <strong>{{ m.title }}</strong>
        </div>
        <button type="button" class="primary" @click="emit('retry', m.lesson_id, m.item_id)">
          立即重刷此题 →
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.mistake-box { display: flex; flex-direction: column; gap: 12px; }
.m-head { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 10px; }
.m-head h3 { margin: 0 0 4px; }
.muted { margin: 0; font-size: 13px; color: var(--muted); }
.m-tabs { display: flex; gap: 6px; flex-wrap: wrap; }
.m-list { display: flex; flex-direction: column; gap: 8px; }
.m-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
}
.m-row > div { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
</style>
