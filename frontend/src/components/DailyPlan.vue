<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import type { LearningPathResponse, ModuleId } from '../types/models'
import { api } from '../api/client'
import { wordbooks } from '../api/wordbooks'
import type { BookSummary } from '../api/wordbooks'
import type { Textbook } from '../api/client'

const props = defineProps<{ path: LearningPathResponse; dueCount: number }>()
const emit = defineEmits<{
  lesson: [id: string]
  review: []
  wordbooks: [id: string]
  openTextbook: [id: string]
}>()

const storage = 'english-study:plan:' + props.path.profile_id
const stages = computed(() => props.path.allowed_stages.filter(s =>
  props.path.modules.some(m => m.lessons.some(l => l.stage === s))))
const labels: Record<string,string> = {
  kids: '少儿', primary: '小学', junior: '初中', senior: '高中',
  cet4: '四级', cet6: '六级', ielts: '雅思', toefl: '托福',
}
const stage = ref('')
const words = ref(10)
try {
  const saved = JSON.parse(localStorage.getItem(storage) || '{}')
  if (stages.value.includes(saved.stage)) stage.value = saved.stage
  if ([5, 10, 15, 20, 30].includes(saved.words)) words.value = saved.words
} catch { /* 存储不可用时使用默认目标。 */ }
watch(stages, values => {
  if (!values.includes(stage.value)) stage.value = values.includes('primary') ? 'primary' : values[0] || ''
}, { immediate: true })
watch([stage, words], () => {
  try { localStorage.setItem(storage, JSON.stringify({stage: stage.value, words: words.value})) } catch { /* 仅本次有效 */ }
})
const topics: Record<ModuleId, [string, string]> = {
  vocabulary: ['单词', '词'], grammar: ['语法', '题'], phonetics: ['拼读', '项'],
  reading: ['阅读', '篇'], listening: ['听力', '项'], speaking: ['跟读', '句'],
}
const tasks = computed(() => {
  const order: ModuleId[] = ['vocabulary', 'listening', 'reading', 'speaking', 'grammar', 'phonetics']
  if (stage.value === 'primary') order.unshift(...order.splice(5, 1))
  return order.flatMap(id => {
    const group = props.path.modules.find(m => m.id === id)
    const list = group?.lessons.filter(l => l.stage === stage.value && l.total_items) || []
    if (!list.length) return []
    const lesson = list.find(l => l.completed_count > 0 && l.percent < 100)
      || list.find(l => l.percent < 100)
      || list[Number(props.path.date.slice(-2)) % list.length]
    const count = props.path.today.find(r => r.module === id && r.stage === stage.value)?.n || 0
    const goal = id === 'vocabulary' ? Math.min(words.value, list.reduce((n, l) => n + l.total_items, 0)) : 1
    return [{ id, title: topics[id][0], unit: topics[id][1], lesson, goal, count }]
  })
})
const next = computed(() => tasks.value.find(t => t.count < t.goal))
const completed = computed(() => tasks.value.filter(t => t.count >= t.goal).length)
function begin() {
  if (props.dueCount || !next.value) emit('review')
  else emit('lesson', next.value.lesson.id)
}

// —— 我的词书（今日配额）与我的教材（断点续学）打通首页计划 ——
const bookList = ref<BookSummary[]>([])
const textbookList = ref<Textbook[]>([])
const extraError = ref('')
let loadRequest = 0

const activeBooks = computed(() =>
  bookList.value.filter(b => !b.trashed && b.total > 0),
)

// 仅展示「已打开且尚未读到末句」的教材；未开始或已读完的不进入断点续学。
const resumeTextbooks = computed(() =>
  textbookList.value.filter(t =>
    !t.trashed && t.visits > 0 && t.sentence_count > 1 && t.position < t.sentence_count - 1,
  ),
)

const modeLabels: Record<string, string> = {
  read: '精读', listen: '精听', dictation: '听写', shadow: '跟读', words: '单词提取', quiz: '阅读理解',
}
function modeLabel(mode: string): string {
  return modeLabels[mode] || '学习'
}

async function loadExtra(): Promise<void> {
  const id = ++loadRequest
  const profile = props.path.profile_id
  const [booksRes, textsRes] = await Promise.allSettled([
    wordbooks.list(profile),
    api.library(profile),
  ])
  if (id !== loadRequest) return
  bookList.value = booksRes.status === 'fulfilled' ? booksRes.value : []
  textbookList.value = textsRes.status === 'fulfilled' ? textsRes.value : []
  if (booksRes.status === 'rejected' || textsRes.status === 'rejected') {
    extraError.value = '词书 / 教材计划加载失败，可点击「我的词书」「我的教材」重试。'
  } else {
    extraError.value = ''
  }
}
onMounted(loadExtra)
// 午夜跨日或前台刷新会替换整个 path 对象，此时同步刷新词书/教材数据。
watch(() => props.path, loadExtra)
</script>

<template>
  <section class="plan" aria-label="今日计划">
    <div class="summary">
      <div class="date">{{ path.date.split('-').join(' / ') }} · 北京时间</div>
      <h1>今日学习计划</h1>
      <div class="selectors">
        <select aria-label="学习方向" v-model="stage">
          <option v-for="s in stages" :key="s" :value="s">{{ labels[s] || s }}</option>
        </select>
        <select v-if="tasks.some(t => t.id === 'vocabulary')" aria-label="每日单词目标" v-model.number="words">
          <option v-for="n in [5,10,15,20,30]" :key="n" :value="n">每天 {{ n }} 词</option>
        </select>
      </div>
      <div class="track" aria-hidden="true">
        <i v-for="t in tasks" :key="t.id"><b :style="{width: Math.min(t.count/t.goal*100,100)+'%'}" /></i>
      </div>
      <p>已达标 {{ completed }} / {{ tasks.length }} 项 · 待复习 {{ dueCount }} 词</p>
      <button class="begin" @click="begin">
        {{ dueCount ? '先复习到期词' : next ? '开始' + next.title + '训练' : '进入复习中心' }} →
      </button>
    </div>
    <div class="steps">
      <button v-for="t in tasks" :key="t.id" :class="{ complete: t.count >= t.goal }"
        @click="emit('lesson', t.lesson.id)">
        <strong>{{ t.title }}</strong>
        <span class="title" :title="t.lesson.title">{{ t.lesson.title }}</span>
        <span>{{ t.count >= t.goal ? '✓ ' : '' }}{{ t.count }} / {{ t.goal }} {{ t.unit }}</span>
      </button>
      <p v-if="!tasks.length">当前档案尚无课程，可在「我的教材」中建课。</p>
    </div>
  </section>

  <section v-if="activeBooks.length || resumeTextbooks.length || extraError" class="extra-plan" aria-label="词书与教材计划">
    <div v-if="activeBooks.length" class="extra-card">
      <h4>📚 在背词书 · 今日配额（点击打开词书）</h4>
      <button
        v-for="b in activeBooks"
        :key="b.id"
        type="button"
        class="extra-row"
        @click="emit('wordbooks', b.id)"
      >
        <strong>{{ b.title }}</strong>
        <span>今日 {{ b.today }} / {{ b.daily_goal }} 词 · 到期复习 {{ b.due }} · 总 {{ b.learned }}/{{ b.total }}</span>
        <span class="mini-track" aria-hidden="true">
          <i :style="{ width: `${Math.min(100, Math.round(b.today / Math.max(1, b.daily_goal) * 100))}%` }" />
        </span>
      </button>
    </div>

    <div v-if="resumeTextbooks.length" class="extra-card">
      <h4>📖 在读教材 · 断点续学</h4>
      <button
        v-for="t in resumeTextbooks"
        :key="t.id"
        type="button"
        class="extra-row"
        @click="emit('openTextbook', t.id)"
      >
        <strong>{{ t.title }}</strong>
        <span>{{ modeLabel(t.mode) }} · 第 {{ t.position + 1 }} / {{ t.sentence_count }} 句</span>
      </button>
    </div>

    <p v-if="extraError" class="extra-error">{{ extraError }}</p>
  </section>
</template>

<style scoped>
.plan { display:grid; grid-template-columns: 34% minmax(0,1fr); background:var(--surface); border-radius:18px; overflow:hidden; border:1px solid var(--border); }
.summary { background:linear-gradient(128deg,#123564,#115456); padding:26px; color:#fff; display:flex; flex-direction:column; align-items:flex-start; justify-content:center; }
.date { font:600 13px/1.5 'Segoe UI',sans-serif; letter-spacing:1px; color:#a9e6d8; }
h1 { font:700 28px/1.35 'Microsoft YaHei',sans-serif; margin:8px 0 16px; }
.selectors { display:flex; flex-wrap:wrap; gap:8px; }
select { background:#183f58; color:var(--on-action); border:1px solid #86adbf; padding:7px 9px; font:inherit; font-size:14px; border-radius:7px; min-height:40px; }
.track { display:flex; width:100%; gap:5px; margin-top:22px; }
.track i { flex:1; height:6px; background:#ffffff38; border-radius:6px; overflow:hidden; }
.track b { display:block; background:#7ee8c6; height:100%; }
.summary p { margin:9px 0 17px; font-size:14px; }
.begin { background:var(--success-soft); color:var(--success); font-weight:700; min-height:44px; border:0; width:100%; }
.begin:hover { background:var(--surface); }
.steps { display:grid; align-content:center; padding:14px 24px; }
.steps button { display:grid; grid-template-columns:3em minmax(0,1fr) auto; gap:12px; align-items:center; min-height:47px; border:0; border-bottom:1px solid var(--border); border-radius:0; text-align:left; padding:10px 6px; font-size:14px; }
.steps button:last-child { border:0; }
.steps button:hover { background:var(--primary-soft); }
.steps span:last-child { font-variant-numeric:tabular-nums; color:var(--primary-ink); }
.steps .complete span:last-child { color:var(--success); font-weight:700; }
.title { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; color:var(--text-secondary); }

.extra-plan { display:grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap:16px; }
.extra-card { background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:14px 16px; }
.extra-card h4 { margin:0 0 10px; font-size:15px; }
.extra-row { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:4px 12px; width:100%; text-align:left; border:0; border-bottom:1px solid var(--border); border-radius:0; padding:9px 4px; background:transparent; cursor:pointer; }
.extra-row:last-child { border-bottom:0; }
.extra-row strong { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.extra-row span { font-size:12.5px; color:var(--muted); font-variant-numeric:tabular-nums; }
.mini-track { grid-column:1 / -1; display:block; height:5px; background:var(--border); border-radius:4px; overflow:hidden; }
.mini-track i { display:block; height:100%; background:var(--primary); }
.extra-error { grid-column:1 / -1; margin:0; color:var(--warning); font-size:13px; }

@media(max-width:760px) {
  .plan { grid-template-columns: minmax(0,1fr); }
  .summary { padding:20px; }
  .steps { padding:8px 12px; }
  .steps button { gap:5px; grid-template-columns:2.6em minmax(0,1fr) auto; font-size:13px; }
}
</style>
