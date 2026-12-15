<script setup lang="ts">
/**
 * 右下角悬浮快捷操作栏：长页面向下滚动后无需手动滚回顶部即可一键「返回上一页」或「回到顶部」。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

defineProps<{
  canGoBack: boolean
  backLabel?: string
}>()

const emit = defineEmits<{
  back: []
}>()

const showTop = ref(false)

function onScroll(): void {
  showTop.value = window.scrollY > 220
}

function scrollToTop(): void {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(() => {
  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })
})
onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
})
</script>

<template>
  <div v-if="showTop || canGoBack" class="float-nav" aria-label="快捷返回与回顶">
    <button
      v-if="canGoBack && showTop"
      type="button"
      class="float-btn back-btn"
      :title="backLabel || '返回上一页'"
      @click="emit('back')"
    >
      ← 返回
    </button>
    <button
      v-if="showTop"
      type="button"
      class="float-btn top-btn"
      title="平滑回到页面顶部"
      @click="scrollToTop"
    >
      ↑ 顶部
    </button>
  </div>
</template>

<style scoped>
.float-nav {
  position: fixed;
  right: 22px;
  bottom: 26px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  z-index: 44;
}
.float-btn {
  padding: 9px 14px;
  border-radius: 999px;
  background: var(--surface-elevated);
  border: 1px solid var(--border-strong);
  color: var(--text);
  font-size: 13px;
  font-weight: 600;
  box-shadow: var(--shadow-md);
}
.back-btn {
  background: var(--action);
  border-color: var(--action);
  color:var(--on-action);
}
.back-btn:hover {
  background: var(--action-hover);
  border-color: var(--action-hover);
}
/* 窄屏用吸顶栏内的返回和回顶按钮，避免浮层遮挡输入与答案。 */
@media (max-width: 1440px) {
  .float-nav {
    display: none;
  }
}
</style>
