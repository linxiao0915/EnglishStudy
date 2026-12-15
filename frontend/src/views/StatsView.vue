<script setup lang="ts">
/**
 * Anki 风格学习统计看板、90 天打卡热力图、FSRS 记忆成熟度与顽固易错词本视图。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { api, buildTtsUrl } from '../api/client'
import type { StatsOverview } from '../types/models'

const props = defineProps<{
  profileId: string
}>()

const emit = defineEmits<{
  openReview: []
  retry: [lessonId: string, itemId: string]
}>()

const stats = ref<StatsOverview | null>(null)
const loading = ref(false)
let audioEl: HTMLAudioElement | null = null

const maturityTotal = computed(() => {
  if (!stats.value) return 0
  const m = stats.value.maturity
  return m.again_due + m.learning + m.young + m.mature
})

function pct(val: number): number {
  return maturityTotal.value > 0 ? Math.round((val / maturityTotal.value) * 100) : 0
}

function speakWord(word: string): void {
  if (!word) return
  if (audioEl) audioEl.pause()
  audioEl = new Audio(buildTtsUrl(word))
  audioEl.play().catch(() => {
    // 忽略浏览器自动播放策略限制
  })
}

async function loadStats(): Promise<void> {
  if (!props.profileId) return
  loading.value = true
  try {
    stats.value = await api.getStatsOverview(props.profileId)
  } finally {
    loading.value = false
  }
}

onMounted(loadStats)
watch(() => props.profileId, loadStats)
</script>

<template>
  <div class="stats-page">
    <div v-if="loading && !stats" class="card">正在加载学习统计...</div>

    <template v-else-if="stats">
      <!-- 顶部四大核心指标 -->
      <section class="kpi-grid">
        <div class="card kpi-card">
          <div class="kpi-label">连续学习打卡 (Streak)</div>
          <div class="kpi-val">{{ stats.streak_days }} <small>天</small></div>
          <div class="kpi-sub">累计活跃 {{ stats.active_days }} 天</div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-label">累计课程作答</div>
          <div class="kpi-val">{{ stats.total_completions }} <small>次</small></div>
          <div class="kpi-sub">含重练 · 约 {{ Math.floor(stats.practice_ms / 60000) }} 分 {{ Math.floor(stats.practice_ms / 1000) % 60 }} 秒</div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-label">FSRS 累计抗遗忘复习</div>
          <div class="kpi-val">{{ stats.total_reviews }} <small>次</small></div>
          <div class="kpi-sub">按北京时间统计</div>
        </div>
        <div class="card kpi-card">
          <div class="kpi-label">本档案生词总量</div>
          <div class="kpi-val">{{ stats.total_vocab }} <small>词</small></div>
          <div class="kpi-sub">多语境来源自动去重</div>
        </div>
      </section>

      <!-- 过去 90 天打卡热力图 -->
      <section class="card">
        <div class="head-row">
          <h3>近 90 天学习记录</h3>
          <div class="legend">
            <span>少</span>
            <i v-for="lv in [0, 1, 2, 3, 4]" :key="lv" class="cell" :class="`lv-${lv}`" />
            <span>多</span>
          </div>
        </div>
        <div class="heatmap-grid">
          <div
            v-for="day in stats.heatmap"
            :key="day.date"
            class="cell"
            :class="`lv-${day.level}`"
            :title="`${day.date}：练习 ${day.completions} 题，复习 ${day.reviews} 次（共 ${day.total}）`"
          />
        </div>
      </section>

      <!-- FSRS 词卡记忆成熟度分布 -->
      <section class="card">
        <div class="head-row">
          <h3>FSRS 词卡记忆成熟度分布</h3>
          <button type="button" class="primary" @click="emit('openReview')">去复习中心巩固 →</button>
        </div>

        <div v-if="maturityTotal === 0" class="muted">
          生词本暂无词汇。可在单词跟打、三阶精听或任意词点击查词中加入生词本。
        </div>
        <template v-else>
          <div class="mat-bar">
            <div class="seg seg-again" :style="{ width: `${pct(stats.maturity.again_due)}%` }" />
            <div class="seg seg-learn" :style="{ width: `${pct(stats.maturity.learning)}%` }" />
            <div class="seg seg-young" :style="{ width: `${pct(stats.maturity.young)}%` }" />
            <div class="seg seg-mature" :style="{ width: `${pct(stats.maturity.mature)}%` }" />
          </div>
          <div class="mat-legend">
            <span><i class="dot seg-again" /> 待巩固/重学 (0天)：{{ stats.maturity.again_due }}</span>
            <span><i class="dot seg-learn" /> 初学记忆 (1–3天)：{{ stats.maturity.learning }}</span>
            <span><i class="dot seg-young" /> 熟悉阶段 (4–20天)：{{ stats.maturity.young }}</span>
            <span><i class="dot seg-mature" /> 长期掌握 (21天+)：{{ stats.maturity.mature }}</span>
          </div>
        </template>
      </section>

      <section v-if="stats.retries?.length" class="card">
        <h3>错题回练 · {{ stats.retries.length }}</h3>
        <div v-for="row in stats.retries" :key="row.lesson_id + ':' + row.item_id" class="hard-row">
          <span>{{ row.title }}</span>
          <button type="button" @click="emit('retry', row.lesson_id, row.item_id)">重练{{ row.module === 'reading' ? '阅读' : '语法' }}</button>
        </div>
      </section>
      <!-- Top 20 顽固易错词本 -->
      <section class="card">
        <h3>易错词 · 跟打失误与复习记录</h3>
        <div v-if="stats.hard_words.length === 0" class="muted">
          目前还没有高失误或遗忘词汇记录，继续保持！
        </div>
        <div v-else class="hard-list">
          <div v-for="hw in stats.hard_words" :key="hw.word" class="hard-row">
            <div>
              <strong>{{ hw.word }}</strong>
              <span v-if="hw.phonetic" class="muted"> {{ hw.phonetic }}</span>
              <span class="lapse-pill">易错指数 {{ hw.mistake_score }}</span>
              <div class="meaning-line">{{ hw.meaning }}</div>
            </div>
            <button type="button" @click="speakWord(hw.word)">▶ 发音</button>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.stats-page { display: flex; flex-direction: column; gap: 16px; }
h3 { margin: 0; }
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }
.kpi-card { display: flex; flex-direction: column; gap: 4px; }
.kpi-label, .kpi-sub, .muted { font-size: 13px; color: var(--muted); }
.kpi-val { font-size: 28px; font-weight: 800; color: var(--text); }
.kpi-val small { font-size: 14px; font-weight: 500; color: var(--muted); }
.head-row { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
.heatmap-grid { display: grid; grid-template-columns: repeat(30, minmax(10px, 1fr)); gap: 4px; }
.cell { aspect-ratio: 1; min-width: 12px; min-height: 12px; border-radius: 3px; }
.legend { display: flex; align-items: center; gap: 4px; font-size: 12px; color: var(--muted); }
.legend .cell { width: 12px; height: 12px; }
.lv-0 { background: var(--border-strong); }
.lv-1 { background: var(--heat-1); }
.lv-2 { background: var(--heat-2); }
.lv-3 { background: var(--heat-3); }
.lv-4 { background: var(--heat-4); }
.mat-bar { height: 14px; background: var(--surface-subtle); border-radius: 999px; overflow: hidden; display: flex; margin-bottom: 10px; }
.seg { height: 100%; }
.seg-again { background: #ef4444; }
.seg-learn { background: #f59e0b; }
.seg-young { background: #3b82f6; }
.seg-mature { background: #10b981; }
.mat-legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; }
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 4px; }
.hard-list { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; }
.hard-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 8px 10px; background: var(--surface-subtle); border-radius: 8px; border: 1px solid var(--border); }
.lapse-pill { margin-left: 8px; background: var(--danger-soft); color: var(--danger); font-size: 12px; font-weight: 700; padding: 2px 8px; border-radius: 999px; }
.meaning-line { font-size: 13.5px; color: var(--text-secondary); margin-top: 2px; }
.hard-row button { flex-shrink: 0; }
@media(max-width: 600px) {
  .heatmap-grid { grid-template-columns: repeat(15, minmax(0, 1fr)); }
  .cell { min-width: 0; min-height: 0; }
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kpi-card { padding:12px; }
}
</style>
