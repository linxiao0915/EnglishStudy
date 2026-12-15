<script setup lang="ts">
/**
 * 递归交互式句法结构树节点组件。
 * 支持展开/折叠子成分，点击任意成分短语即可调用离线语音朗读。
 */
import { ref } from 'vue'
import type { SyntaxTreeItem } from '../api/syntax'

defineOptions({ name: 'SyntaxTreeNode' })

defineProps<{
  node: SyntaxTreeItem
  depth?: number
}>()

const emit = defineEmits<{
  speak: [text: string]
}>()

const expanded = ref(true)
</script>

<template>
  <div class="tree-node" :class="{ root: !depth }">
    <div class="node-bar">
      <button
        v-if="node.children && node.children.length > 0"
        type="button"
        class="toggle-btn"
        :aria-label="expanded ? '折叠子结构' : '展开子结构'"
        @click="expanded = !expanded"
      >
        {{ expanded ? '▾' : '▸' }}
      </button>
      <span v-else class="leaf-dot">•</span>

      <span class="role-badge">{{ node.label }}</span>
      <span class="node-text">{{ node.text }}</span>
      <button
        type="button"
        class="mini-speak"
        title="朗读该语法成分"
        @click="emit('speak', node.text)"
      >
        🔊
      </button>
    </div>

    <div v-if="expanded && node.children && node.children.length > 0" class="children-list">
      <SyntaxTreeNode
        v-for="(child, idx) in node.children"
        :key="idx"
        :node="child"
        :depth="(depth || 0) + 1"
        @speak="(t) => emit('speak', t)"
      />
    </div>
  </div>
</template>

<style scoped>
.tree-node {
  position: relative;
  padding-left: 16px;
  border-left: 2px solid var(--border-strong);
  margin-top: 6px;
}
.tree-node.root {
  padding-left: 0;
  border-left: none;
  margin-top: 0;
}
.node-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 6px 10px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.toggle-btn {
  padding: 0 6px;
  min-height: 24px;
  font-size: 13px;
  background: var(--surface-subtle);
  border-color: transparent;
}
.leaf-dot {
  color: var(--muted);
  font-weight: 700;
  padding: 0 4px;
}
.role-badge {
  background: var(--primary-soft);
  color: var(--primary-ink);
  font-size: 12px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
}
.node-text {
  font-weight: 600;
  color: var(--text);
}
.mini-speak {
  margin-left: auto;
  padding: 2px 8px;
  min-height: 26px;
  font-size: 12px;
  background: transparent;
  border-color: transparent;
}
.children-list {
  margin-left: 10px;
}
</style>
