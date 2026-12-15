<script setup lang="ts">
/**
 * 小学/少儿档案专属星星闯关里程碑轨道、六大能力可交互勋章墙、首次达成庆祝条与 25 分钟护眼提醒组件。
 * 仅对 kids / primary 权限档案渲染，不影响成人四六级/雅思托福极简备考界面。
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { LearningPathResponse, ModuleId } from '../types/models'

const props = defineProps<{
  path: LearningPathResponse
}>()

const emit = defineEmits<{
  selectModule: [moduleId: ModuleId]
}>()

interface LevelMilestone {
  min: number
  next: number
  title: string
  short: string
  reward: string
}

const LEVELS: LevelMilestone[] = [
  { min: 0, next: 10, title: 'Lv.1 英语小萌新 🌱', short: '启程', reward: '小萌新徽章' },
  { min: 10, next: 30, title: 'Lv.2 拼读小探险家 🧭', short: '10⭐', reward: '探险家罗盘' },
  { min: 30, next: 60, title: 'Lv.3 词汇小达人 🏅', short: '30⭐', reward: '词汇金奖章' },
  { min: 60, next: 120, title: 'Lv.4 阅读小博士 🎓', short: '60⭐', reward: '博士小皇冠' },
  { min: 120, next: 200, title: 'Lv.5 双语金话筒 👑', short: '120⭐', reward: '双语金话筒' },
]

const MILESTONE_NODES = [10, 30, 60, 120, 200]

const totalStars = computed(() => props.path.completed_items)
const todayStars = computed(() => props.path.today.reduce((sum, r) => sum + r.n, 0))

const currentLevel = computed<LevelMilestone>(() => {
  for (let i = LEVELS.length - 1; i >= 0; i--) {
    const lv = LEVELS[i]
    if (lv && totalStars.value >= lv.min) return lv
  }
  return LEVELS[0]!
})

const levelPercent = computed(() => {
  const lv = currentLevel.value
  const span = Math.max(1, lv.next - lv.min)
  return Math.min(100, Math.round(((totalStars.value - lv.min) / span) * 100))
})

const nextMilestone = computed(() => MILESTONE_NODES.find((m) => totalStars.value < m) ?? null)

// 首次突破新里程碑时展示温和的闯关庆祝条，按档案持久化已庆祝的最高节点
const celebratedMilestone = ref(0)
const storageKey = computed(() => `english-study:kids-milestone:${props.path.profile_id}`)

function loadCelebrated(): void {
  try {
    celebratedMilestone.value = Number(localStorage.getItem(storageKey.value) || '0') || 0
  } catch {
    celebratedMilestone.value = 0
  }
}

watch(storageKey, loadCelebrated, { immediate: true })

const highestReached = computed(() => {
  let top = 0
  for (const m of MILESTONE_NODES) {
    if (totalStars.value >= m) top = m
  }
  return top
})

const pendingCelebration = computed(() =>
  highestReached.value > 0 && highestReached.value > celebratedMilestone.value
    ? highestReached.value
    : 0,
)

function acknowledgeCelebration(): void {
  celebratedMilestone.value = highestReached.value
  try {
    localStorage.setItem(storageKey.value, String(highestReached.value))
  } catch {
    /* 仅本次会话生效 */
  }
}

const badges = computed<Array<{ id: ModuleId; icon: string; name: string; target: number; done: number }>>(() => {
  const doneOf = (id: ModuleId) =>
    props.path.modules.find((m) => m.id === id)?.completed_items ?? 0
  return [
    { id: 'phonetics', icon: '🔤', name: '拼读能手', target: 3, done: doneOf('phonetics') },
    { id: 'vocabulary', icon: '📖', name: '词汇探险家', target: 15, done: doneOf('vocabulary') },
    { id: 'listening', icon: '🎧', name: '顺风小耳朵', target: 3, done: doneOf('listening') },
    { id: 'speaking', icon: '🎙', name: '开口金话筒', target: 3, done: doneOf('speaking') },
    { id: 'reading', icon: '📚', name: '绘本小书虫', target: 2, done: doneOf('reading') },
    { id: 'grammar', icon: '🧩', name: '语法小管家', target: 2, done: doneOf('grammar') },
  ]
})

// 前台专注满 25 分钟弹出温和护眼远眺提醒
const EYE_CARE_SEC = 25 * 60
const activeSec = ref(0)
const showEyeCare = ref(false)
let ticker: number | undefined

onMounted(() => {
  ticker = window.setInterval(() => {
    if (!document.hidden && !showEyeCare.value) {
      activeSec.value += 15
      if (activeSec.value >= EYE_CARE_SEC) {
        showEyeCare.value = true
      }
    }
  }, 15000)
})

onBeforeUnmount(() => {
  window.clearInterval(ticker)
})

function resetEyeCare(): void {
  activeSec.value = 0
  showEyeCare.value = false
}
</script>

<template>
  <section class="kids-bar" aria-label="闯关星星与勋章">
    <div v-if="showEyeCare" class="eye-care" role="status">
      <span>👀 已经连续认真学习 25 分钟啦！快去窗边看看远处的绿树、喝口水休息 2 分钟吧～</span>
      <button type="button" class="primary" @click="resetEyeCare">我休息好啦，继续加油</button>
    </div>

    <div v-if="pendingCelebration" class="celebrate-banner" role="status">
      <span>
        🎉 太棒啦！累计集满 <strong>{{ pendingCelebration }} ⭐</strong>，成功解锁「{{ currentLevel.title }} · {{ currentLevel.reward }}」！
      </span>
      <button type="button" class="primary" @click="acknowledgeCelebration">收下勋章 ✨</button>
    </div>

    <div class="kids-main">
      <div class="star-summary">
        <div class="lv-pill">{{ currentLevel.title }}</div>
        <div class="star-count">
          ⭐ 累计获得 <strong>{{ totalStars }}</strong> 颗星
          <span class="today-pill">今日 +{{ todayStars }} ⭐</span>
        </div>
        <div class="lv-track" aria-hidden="true">
          <div class="lv-fill" :style="{ width: `${levelPercent}%` }" />
        </div>
        <div class="milestone-nodes" aria-label="闯关里程碑节点">
          <span
            v-for="node in MILESTONE_NODES"
            :key="node"
            class="ms-node"
            :class="{ reached: totalStars >= node, target: nextMilestone === node }"
          >
            {{ totalStars >= node ? '✓' : '★' }} {{ node }}⭐
          </span>
        </div>
        <small v-if="nextMilestone !== null">
          再收集 {{ nextMilestone - totalStars }} 颗星即可点亮下一关（{{ nextMilestone }}⭐）！
        </small>
        <small v-else>太棒啦！你已经点亮全部星星闯关里程碑！</small>
      </div>

      <div class="badge-wall">
        <button
          v-for="b in badges"
          :key="b.id"
          type="button"
          class="badge-card"
          :class="{ unlocked: b.done >= b.target }"
          :title="`点击进入「${b.name}」对应模块继续集星`"
          @click="emit('selectModule', b.id)"
        >
          <span class="b-icon">{{ b.icon }}</span>
          <div class="b-info">
            <div class="b-name">{{ b.name }}</div>
            <small>{{ b.done >= b.target ? '✨ 已点亮' : `${b.done} / ${b.target} ⭐` }}</small>
          </div>
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.kids-bar {
  background: linear-gradient(135deg, var(--warning-soft), var(--warning-soft) 55%, var(--primary-soft));
  border: 1px solid var(--warning);
  border-radius: 16px;
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.eye-care {
  background: var(--success-soft);
  border: 1px solid var(--success);
  color: var(--success);
  border-radius: 10px;
  padding: 10px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-weight: 600;
}
.celebrate-banner {
  background: var(--warning-soft);
  border: 1px solid var(--warning);
  color: var(--warning);
  border-radius: 10px;
  padding: 10px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-weight: 700;
}
.kids-main {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
}
.star-summary {
  flex: 1 1 280px;
  display: flex;
  flex-direction: column;
  gap: 7px;
}
.lv-pill {
  align-self: flex-start;
  background: var(--warning-fill);
  color:var(--on-action);
  font-weight: 800;
  font-size: 13px;
  padding: 3px 12px;
  border-radius: 999px;
}
.star-count {
  font-size: 16px;
  color: var(--warning);
}
.star-count strong {
  font-size: 22px;
  color: var(--warning);
}
.today-pill {
  margin-left: 8px;
  font-size: 12px;
  font-weight: 700;
  background: var(--surface);
  color: var(--warning);
  padding: 2px 8px;
  border-radius: 999px;
}
.lv-track {
  height: 8px;
  background: var(--border-strong);
  border-radius: 999px;
  overflow: hidden;
  max-width: 340px;
}
.lv-fill {
  height: 100%;
  background: linear-gradient(90deg, #f59e0b, #10b981);
}
.milestone-nodes {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.ms-node {
  font-size: 11.5px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--warning);
  color: var(--warning);
}
.ms-node.reached {
  background: var(--positive-fill);
  border-color: var(--positive-fill);
  color:var(--on-action);
}
.ms-node.target {
  background: var(--surface);
  border: 1.5px solid var(--warning);
  color: var(--warning);
}
.star-summary small {
  color: var(--warning);
  font-size: 12.5px;
}
.badge-wall {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  flex: 1 1 410px;
  min-width: 0;
  gap: 8px;
}
@media (max-width: 520px) {
  .badge-wall { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kids-bar { padding: 14px; }
}
.badge-card {
  display: flex;
  align-items: center;
  gap: 8px;
  text-align: left;
  background: var(--surface);
  border: 1px dashed var(--border-strong);
  border-radius: 10px;
  padding: 8px 10px;
  min-width: 0;
  cursor: pointer;
}
.badge-card:hover {
  opacity: 1;
  border-color: var(--warning);
}
.badge-card.unlocked {
  opacity: 1;
  background: var(--surface);
  border: 1px solid var(--warning);
  box-shadow: 0 2px 6px rgba(245, 158, 11, 0.14);
}
.b-icon {
  font-size: 20px;
}
.b-info {
  display: flex;
  flex-direction: column;
}
.b-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}
.badge-card small {
  font-size: 11.5px;
  color: var(--muted);
}
.badge-card.unlocked small {
  color: var(--warning);
  font-weight: 700;
}
</style>
