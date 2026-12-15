<script setup lang="ts">
/**
 * 现代可折叠左侧分栏导航 + 移动端底部常驻导航栏（对标 TypeWords / Word Atlas）。
 * 将原本拥挤在顶部的 13 个扁平按钮整理为 4 个清晰分组：首页与复习、六大能力、个人资源库、专项工坊。
 */
import type { ModuleId } from '../types/models'

export type ActiveView =
  | 'home'
  | 'lesson'
  | 'review'
  | 'writing'
  | 'syntax'
  | 'creator'
  | 'stats'
  | 'wordbooks'

const props = defineProps<{
  activeView: ActiveView
  selectedModule: ModuleId | 'all'
  dueCount: number
  collapsed: boolean
}>()

const emit = defineEmits<{
  selectModule: [mod: ModuleId | 'all']
  navigate: [view: ActiveView]
  toggleCollapse: []
  openSearch: []
}>()

const MODULE_ITEMS: Array<{ id: ModuleId; label: string; short: string; icon: string }> = [
  { id: 'phonetics', label: '1. 音标拼读', short: '音标', icon: '🔤' },
  { id: 'vocabulary', label: '2. 单词训练', short: '单词', icon: '🗂️' },
  { id: 'grammar', label: '3. 语法专题', short: '语法', icon: '📐' },
  { id: 'reading', label: '4. 阅读理解', short: '阅读', icon: '📖' },
  { id: 'listening', label: '5. 听力精听', short: '听力', icon: '🎧' },
  { id: 'speaking', label: '6. 口语跟读', short: '口语', icon: '🎙️' },
]

function isModActive(mod: ModuleId | 'all'): boolean {
  return props.activeView === 'home' && props.selectedModule === mod
}
</script>

<template>
  <aside class="sidebar" :class="{ collapsed }" aria-label="主导航栏">
    <div class="brand-row">
      <button type="button" class="brand-btn" title="返回学习路径总览" @click="emit('selectModule', 'all')">
        <span class="brand-logo" aria-hidden="true">E</span>
        <span v-if="!collapsed" class="brand-name">EnglishStudy</span>
      </button>
      <button
        type="button"
        class="collapse-btn"
        :title="collapsed ? '展开侧边栏' : '收起侧边栏'"
        @click="emit('toggleCollapse')"
      >
        {{ collapsed ? '»' : '«' }}
      </button>
    </div>

    <button
      type="button"
      class="quick-search-btn"
      title="全局极速查词与跳转 (Ctrl+K)"
      @click="emit('openSearch')"
    >
      <span aria-hidden="true">🔍</span>
      <template v-if="!collapsed">
        <span class="qs-text">查词 / 跳转</span>
        <kbd>Ctrl K</kbd>
      </template>
    </button>

    <div class="nav-scroll">
      <div class="nav-group">
        <div v-if="!collapsed" class="group-title">核心学习</div>
        <button
          type="button"
          class="nav-item"
          :class="{ active: isModActive('all') }"
          title="学习路径总览"
          @click="emit('selectModule', 'all')"
        >
          <span class="nav-ico">🏠</span>
          <span v-if="!collapsed" class="nav-label">学习路径总览</span>
        </button>
        <button
          type="button"
          class="nav-item"
          :class="{ active: activeView === 'review' }"
          title="FSRS 复习中心"
          @click="emit('navigate', 'review')"
        >
          <span class="nav-ico">🧠</span>
          <span v-if="!collapsed" class="nav-label">复习中心</span>
          <span v-if="dueCount > 0" class="due-pill" :class="{ compact: collapsed }">
            {{ dueCount > 99 ? '99+' : dueCount }}
          </span>
        </button>
      </div>

      <div class="nav-group">
        <div v-if="!collapsed" class="group-title">六大能力阶梯</div>
        <button
          v-for="item in MODULE_ITEMS"
          :key="item.id"
          type="button"
          class="nav-item"
          :class="{ active: isModActive(item.id) }"
          :title="item.label"
          @click="emit('selectModule', item.id)"
        >
          <span class="nav-ico">{{ item.icon }}</span>
          <span v-if="!collapsed" class="nav-label">{{ item.label }}</span>
        </button>
      </div>

      <div class="nav-group">
        <div v-if="!collapsed" class="group-title">个人资源库</div>
        <button
          type="button"
          class="nav-item"
          :class="{ active: activeView === 'wordbooks' }"
          title="我的词书"
          @click="emit('navigate', 'wordbooks')"
        >
          <span class="nav-ico">📚</span>
          <span v-if="!collapsed" class="nav-label">我的词书</span>
        </button>
        <button
          type="button"
          class="nav-item"
          :class="{ active: activeView === 'creator' }"
          title="我的教材"
          @click="emit('navigate', 'creator')"
        >
          <span class="nav-ico">📰</span>
          <span v-if="!collapsed" class="nav-label">我的教材</span>
        </button>
      </div>

      <div class="nav-group">
        <div v-if="!collapsed" class="group-title">专项工坊与统计</div>
        <button
          type="button"
          class="nav-item"
          :class="{ active: activeView === 'writing' }"
          title="写作与语法纠错"
          @click="emit('navigate', 'writing')"
        >
          <span class="nav-ico">✍️</span>
          <span v-if="!collapsed" class="nav-label">写作纠错</span>
        </button>
        <button
          type="button"
          class="nav-item"
          :class="{ active: activeView === 'syntax' }"
          title="英语长难句精析"
          @click="emit('navigate', 'syntax')"
        >
          <span class="nav-ico">🔬</span>
          <span v-if="!collapsed" class="nav-label">句子精析</span>
        </button>
        <button
          type="button"
          class="nav-item"
          :class="{ active: activeView === 'stats' }"
          title="学习看板与热力图"
          @click="emit('navigate', 'stats')"
        >
          <span class="nav-ico">📊</span>
          <span v-if="!collapsed" class="nav-label">学习看板</span>
        </button>
      </div>
    </div>
  </aside>

  <!-- 移动端 / 窄屏平板底部快捷导航栏 -->
  <nav class="mobile-tabs" aria-label="快捷导航">
    <button type="button" :class="{ active: isModActive('all') }" @click="emit('selectModule', 'all')">
      <span>🏠</span><small>首页</small>
    </button>
    <button type="button" :class="{ active: activeView === 'wordbooks' }" @click="emit('navigate', 'wordbooks')">
      <span>📚</span><small>词书</small>
    </button>
    <button type="button" :class="{ active: activeView === 'creator' }" @click="emit('navigate', 'creator')">
      <span>📰</span><small>教材</small>
    </button>
    <button type="button" :class="{ active: activeView === 'syntax' }" @click="emit('navigate', 'syntax')">
      <span>🔬</span><small>精析</small>
    </button>
    <button type="button" :class="{ active: activeView === 'review' }" @click="emit('navigate', 'review')">
      <span>🧠</span><small>复习{{ dueCount ? `(${dueCount})` : '' }}</small>
    </button>
  </nav>
</template>

<style scoped>
.sidebar {
  width: 232px;
  flex-shrink: 0;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border);
  position: sticky;
  top: 0;
  height: 100vh;
  display: flex;
  flex-direction: column;
  padding: 14px 10px;
  gap: 10px;
  transition: width 0.2s ease, background-color 0.2s ease;
  z-index: 35;
}
.sidebar.collapsed {
  width: 66px;
  padding: 14px 8px;
}
.brand-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.brand-btn {
  display: flex;
  align-items: center;
  gap: 10px;
  border: none;
  background: transparent;
  padding: 4px;
  font-weight: 800;
  font-size: 17px;
  color: var(--text);
}
.brand-btn:hover {
  background: transparent;
}
.brand-logo {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: linear-gradient(135deg, var(--action), #0369a1);
  color:var(--on-action);
  display: grid;
  place-items: center;
  font-weight: 900;
  font-size: 17px;
  flex-shrink: 0;
}
.brand-name {
  white-space: nowrap;
  letter-spacing: -0.3px;
}
.collapse-btn {
  padding: 4px 8px;
  font-size: 13px;
  color: var(--muted);
  border-color: transparent;
  background: transparent;
}
.quick-search-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  color: var(--muted);
  font-size: 13px;
  justify-content: center;
}
.qs-text {
  flex: 1;
  text-align: left;
}
.quick-search-btn kbd {
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 5px;
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--muted);
  font-family: ui-monospace, monospace;
}
.nav-scroll {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-right: 2px;
}
.nav-group {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.group-title {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  color: var(--muted);
  padding: 0 10px 4px;
}
.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 14px;
  text-align: left;
  position: relative;
}
.sidebar.collapsed .nav-item {
  justify-content: center;
  padding: 9px 0;
}
.nav-item:hover {
  background: var(--surface-hover);
  border-color: transparent;
  color: var(--text);
}
.nav-item.active {
  background: var(--primary-soft);
  color: var(--primary-ink);
  font-weight: 700;
  border-color: transparent;
}
.nav-ico {
  font-size: 16px;
  line-height: 1;
  flex-shrink: 0;
}
.nav-label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.due-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--negative-fill);
  color:var(--on-action);
}
.due-pill.compact {
  position: absolute;
  top: 2px;
  right: 4px;
  padding: 0 5px;
  font-size: 10px;
}

.mobile-tabs {
  display: none;
}

@media (max-width: 880px) {
  .sidebar {
    display: none;
  }
  .mobile-tabs {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    background: var(--topbar-bg);
    backdrop-filter: blur(10px);
    border-top: 1px solid var(--border);
    padding: 4px 6px env(safe-area-inset-bottom, 6px);
    z-index: 45;
  }
  .mobile-tabs button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    border: none;
    background: transparent;
    padding: 6px 2px;
    font-size: 18px;
    color: var(--muted);
  }
  .mobile-tabs button small {
    font-size: 11px;
  }
  .mobile-tabs button.active {
    color: var(--primary-ink);
    font-weight: 700;
  }
}
</style>
