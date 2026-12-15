<script setup lang="ts">
/**
 * 系统学习路径看板与分模块单元列表视图。
 * 1. 总览模式：按科学顺序展示 6 大能力模块进度与前 3 个单元预览（支持数百单元不卡顿）。
 * 2. 单模块模式：支持按词书/专题（book）筛选、关键词搜索与每页 24 单元分页浏览。
 */
import { computed, ref, watch } from 'vue'
import type { LearningPathResponse, ModuleId } from '../types/models'
import DailyPlan from '../components/DailyPlan.vue'
import GrammarWorkshop from '../components/GrammarWorkshop.vue'
import KidsAchievementBar from '../components/KidsAchievementBar.vue'

const PAGE_SIZE = 24

const props = defineProps<{
  learningPath: LearningPathResponse | null
  selectedModule: ModuleId | 'all'
  dueCount: number
}>()

const emit = defineEmits<{
  selectModule: [moduleId: ModuleId | 'all']
  openLesson: [lessonId: string]
  openReview: []
  wordbooks: [id?: string]
  openTextbook: [id: string]
}>()

const selectedBook = ref<string>('ALL')
const searchText = ref('')
const page = ref(1)

watch(
  () => [props.selectedModule, props.learningPath?.profile_id],
  () => {
    selectedBook.value = 'ALL'
    searchText.value = ''
    page.value = 1
  },
)

watch([selectedBook, searchText], () => {
  page.value = 1
})

const isKidsProfile = computed(() =>
  Boolean(
    props.learningPath?.allowed_stages.length &&
      props.learningPath.allowed_stages.every((s) => s === 'kids' || s === 'primary'),
  ),
)

const activeModuleData = computed(() => {
  if (!props.learningPath || props.selectedModule === 'all') return null
  return props.learningPath.modules.find((m) => m.id === props.selectedModule) ?? null
})

const bookOptions = computed(() => {
  if (!activeModuleData.value) return []
  const set = new Set<string>()
  for (const l of activeModuleData.value.lessons) {
    if (l.book) set.add(l.book)
  }
  return Array.from(set)
})

const filteredLessons = computed(() => {
  if (!activeModuleData.value) return []
  const q = searchText.value.trim().toLowerCase()
  return activeModuleData.value.lessons.filter((l) => {
    if (selectedBook.value !== 'ALL' && l.book !== selectedBook.value) return false
    if (q && !l.title.toLowerCase().includes(q) && !l.subtitle.toLowerCase().includes(q)) {
      return false
    }
    return true
  })
})

const totalPages = computed(() => Math.max(1, Math.ceil(filteredLessons.value.length / PAGE_SIZE)))

const pagedLessons = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE
  return filteredLessons.value.slice(start, start + PAGE_SIZE)
})
</script>

<template>
  <div v-if="learningPath" class="path-page">
    <KidsAchievementBar
      v-if="selectedModule === 'all' && isKidsProfile"
      :path="learningPath"
      @select-module="emit('selectModule', $event)"
    />
    <DailyPlan v-if="selectedModule === 'all'" :path="learningPath" :due-count="dueCount"
      @lesson="emit('openLesson', $event)" @review="emit('openReview')"
      @wordbooks="(id) => emit('wordbooks', id)" @open-textbook="(id) => emit('openTextbook', id)" />
    <h2 v-if="selectedModule === 'all'" class="section-heading">全部课程
      <small>已完成 {{ learningPath.completed_items }} / {{ learningPath.total_items }} 项</small>
    </h2>

    <!-- 总览模式：六大能力模块阶梯卡片（每模块仅预览前 3 单元，避免海量词库卡顿） -->
    <section v-if="selectedModule === 'all'" class="module-grid">
      <article v-for="mod in learningPath.modules" :key="mod.id" class="card module-card">
        <div class="mod-head">
          <span class="step-badge">第 {{ mod.order }} 步</span>
          <span class="muted">共 {{ mod.lesson_count }} 单元 · {{ mod.percent }}%</span>
        </div>
        <h3>{{ mod.name }}</h3>
        <div class="en-sub">{{ mod.en_name }}</div>
        <p class="muted">{{ mod.goal }}</p>

        <div class="progress-track">
          <div class="progress-fill" :style="{ width: `${mod.percent}%` }" />
        </div>

        <div class="unit-preview">
          <div v-if="mod.lessons.length === 0" class="empty-unit">当前学段暂未配置单元</div>
          <button
            v-for="lesson in mod.lessons.slice(0, 3)"
            :key="lesson.id"
            type="button"
            class="unit-link"
            @click="emit('openLesson', lesson.id)"
          >
            <span class="unit-title">{{ lesson.title }}</span>
            <span class="badge" :class="{ done: lesson.percent === 100 }">
              {{ lesson.completed_count }}/{{ lesson.total_items }}
            </span>
          </button>
          <div v-if="mod.lessons.length > 3" class="more-hint">
            还有 {{ mod.lessons.length - 3 }} 个单元，点击下方进入模块查看全部…
          </div>
        </div>

        <button type="button" class="enter-mod" @click="emit('selectModule', mod.id)">
          进入「{{ mod.name }}」全部 {{ mod.lesson_count }} 个单元 →
        </button>
      </article>
    </section>

    <!-- 单模块聚焦模式（按词书/专题筛选 + 搜索 + 分页） -->
    <section v-else-if="activeModuleData" class="single-module">
      <div class="card mod-header">
        <div>
          <span class="step-badge">
            第 {{ activeModuleData.order }} 步 · {{ activeModuleData.en_name }} · 共 {{ activeModuleData.lesson_count }} 单元
          </span>
          <h2>{{ activeModuleData.name }}</h2>
          <p class="muted">{{ activeModuleData.goal }}</p>
        </div>
        <button v-if="selectedModule === 'vocabulary'" class="primary" @click="emit('wordbooks')">我的词书 · 导入单词</button>
        <button type="button" @click="emit('selectModule', 'all')">← 返回学习路径总览</button>
      </div>

      <GrammarWorkshop
        v-if="selectedModule === 'grammar'"
        :allowed-stages="learningPath.allowed_stages"
      />

      <div v-if="bookOptions.length > 0 || activeModuleData.lessons.length > 8" class="card filter-bar">
        <div v-if="bookOptions.length > 0" class="book-tabs">
          <button
            type="button"
            :class="{ primary: selectedBook === 'ALL' }"
            @click="selectedBook = 'ALL'"
          >
            全部专题 ({{ activeModuleData.lessons.length }})
          </button>
          <button
            v-for="book in bookOptions"
            :key="book"
            type="button"
            :class="{ primary: selectedBook === book }"
            @click="selectedBook = book"
          >
            {{ book }}
          </button>
        </div>
        <input
          v-model="searchText"
          type="text"
          class="search-input"
          placeholder="搜索单元标题或关键词..."
        />
      </div>

      <div class="lesson-grid">
        <article v-for="lesson in pagedLessons" :key="lesson.id" class="card lesson-card">
          <div class="mod-head">
            <span class="badge">{{ lesson.stage.toUpperCase() }}</span>
            <span class="muted">
              {{ lesson.book ? `${lesson.book} · ` : '' }}Unit {{ lesson.unit_order }}
            </span>
          </div>
          <h3>{{ lesson.title }}</h3>
          <p class="muted">{{ lesson.subtitle }}</p>
          <div class="progress-row">
            <div class="progress-track">
              <div class="progress-fill" :style="{ width: `${lesson.percent}%` }" />
            </div>
            <span>{{ lesson.completed_count }} / {{ lesson.total_items }} ({{ lesson.percent }}%)</span>
          </div>
          <button type="button" class="primary" @click="emit('openLesson', lesson.id)">
            开始 / 继续本单元
          </button>
        </article>
      </div>

      <div v-if="totalPages > 1" class="pager">
        <button type="button" :disabled="page <= 1" @click="page--">上一页</button>
        <span>第 {{ page }} / {{ totalPages }} 页（共 {{ filteredLessons.length }} 个单元）</span>
        <button type="button" :disabled="page >= totalPages" @click="page++">下一页</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.path-page {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.section-heading { font-size: 19px; margin: 8px 0 0; }
.section-heading small { font-weight: 400; font-size: 14px; color: var(--muted); padding-left: 8px; }
.mod-header h2,
.module-card h3,
.lesson-card h3 {
  margin: 4px 0 6px;
}
.muted {
  margin: 0;
  color: var(--muted);
  font-size: 14px;
}
.module-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
  gap: 16px;
}
.module-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.mod-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.step-badge {
  display: inline-block;
  font-size: 12px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary-ink);
}
.en-sub {
  font-size: 12px;
  color: var(--muted);
  margin-top: -6px;
}
.progress-track {
  width: 100%;
  height: 8px;
  border-radius: 999px;
  background: var(--border-strong);
  overflow: hidden;
}
.progress-fill {
  height: 100%;
  background: var(--primary);
}
.unit-preview {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
}
.unit-link {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  text-align: left;
  font-size: 13px;
  background: var(--surface-subtle);
}
.unit-link .badge { flex-shrink:0; white-space:nowrap; }
.unit-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.more-hint,
.empty-unit {
  font-size: 12px;
  color: var(--muted);
}
.enter-mod {
  margin-top: auto;
  font-weight: 600;
}
.single-module {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.mod-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.book-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.search-input {
  min-width: 220px;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.lesson-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
  gap: 16px;
}
.lesson-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.progress-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
}
.pager {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 14px;
  padding: 8px 0;
}
</style>
