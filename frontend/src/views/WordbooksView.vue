<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { wordbooks, type BookDetail, type BookSummary, type BookWord } from '../api/wordbooks'
import WordbookEditor from '../components/WordbookEditor.vue'
import WordbookPractice from '../components/WordbookPractice.vue'

const props = defineProps<{ profileId: string; initialBookId?: string }>()
const emit = defineEmits<{ updated: [] }>()
const list = shallowRef<BookSummary[]>([])
const book = shallowRef<BookDetail>()
const editing = ref(false)
const round = shallowRef<{ mode: string; words: BookWord[] }>()
const busy = ref(false)
const error = ref('')
const trash = ref(false)
const query = ref('')
const category = ref('')
const unit = ref(1)
const method = ref('choice')
const search = ref('')
const colors: Record<string,string> = { blue:'#2456b6', teal:'#08786d', amber:'#9c5406', violet:'#7048b2', rose:'#ac3856' }
const active = computed(() => list.value.filter(b => b.trashed === trash.value))
const categories = computed(() => [...new Set(active.value.map(b => b.category).filter(Boolean))].sort())
const filtered = computed(() => active.value.filter(b => (!category.value || category.value === b.category) &&
  (b.title + ' ' + b.category).toLowerCase().includes(query.value.trim().toLowerCase())))
const remaining = (b: BookSummary) => Math.min(b.total - b.learned, Math.max(0, b.daily_goal - b.today))
function forecast(b: BookSummary) {
  if (b.total === b.learned) return '已学完全部新词'
  const days = Math.ceil((b.total - b.learned - remaining(b)) / b.daily_goal)
  if (!days) return '预计今天学完新词'
  const date = new Date(Date.now() + days * 86400000)
  return '预计 ' + date.toLocaleDateString('zh-CN', {timeZone:'Asia/Shanghai',month:'long',day:'numeric'}) + ' 学完新词'
}
const browse = computed(() => {
  const b = book.value
  if (!b) return []
  const q = search.value.trim().toLowerCase()
  if (q) return b.words.filter(w => (w.word + ' ' + w.meaning).toLowerCase().includes(q)).slice(0, 200)
  return b.words.slice((unit.value-1)*b.unit_size,unit.value*b.unit_size)
})
function practice(scope: 'new'|'review'|'wrong'|'unit') {
  const b = book.value
  if (!b) return
  const words = scope === 'new' ? b.words.filter(w => !w.learned).slice(0,remaining(b)) :
    scope === 'review' ? b.words.filter(w => w.due) :
    scope === 'wrong' ? b.words.filter(w => w.wrong) : browse.value
  if (words.length) round.value = { mode: scope === 'review' ? 'review' : method.value, words }
}
async function load(id = '', quiet = false) {
  const previous = book.value
  const ticket = ++request
  if (!quiet) busy.value = true
  error.value = ''
  try {
    const next = id ? await wordbooks.get(props.profileId,id) : await wordbooks.list(props.profileId)
    if (ticket !== request) return
    if (Array.isArray(next)) {
      list.value = next
      book.value = undefined
      if (!categories.value.includes(category.value)) category.value = ''
    } else {
      if (previous?.id !== next.id) {
        search.value = ''
        unit.value = Math.floor(Math.max(0,next.words.findIndex(w => !w.learned)) / next.unit_size) + 1
      }
      unit.value = Math.min(unit.value,Math.ceil(next.total/next.unit_size))
      book.value = next
    }
  } catch (e) {
    if (ticket === request) error.value = e instanceof Error ? e.message : '加载失败，请重试。'
  } finally {
    if (ticket === request) busy.value = false
  }
}
let request = 0
function leavePractice() {
  round.value = undefined
  emit('updated')
  load(book.value?.id)
}
function saved(id: string) {
  editing.value = false
  query.value = category.value = search.value = ''
  load(id)
}
async function move(b: BookSummary) {
  busy.value = true
  ++request
  try {
    await wordbooks.trash(props.profileId,b.id,!b.trashed)
    await load()
  } catch(e) {
    error.value = e instanceof Error ? e.message : '操作失败'
    busy.value = false
  }
}
watch(trash, () => { category.value = query.value = '' })
function refresh() {
  if (!document.hidden && !busy.value && !editing.value && !round.value) load(book.value?.id,true)
}
let timer: ReturnType<typeof setInterval>
onMounted(() => {
  load(props.initialBookId || '')
  timer = setInterval(refresh,60000)
  document.addEventListener('visibilitychange',refresh)
})
onUnmounted(() => {
  clearInterval(timer)
  document.removeEventListener('visibilitychange',refresh)
})
</script>

<template>
  <WordbookEditor v-if="editing" :profile-id="profileId" :book="book" @cancel="editing = false" @saved="saved" />
  <WordbookPractice v-else-if="round && book" :profile-id="profileId" :book-id="book.id" :title="book.title"
    :words="round.words" :pool="book.words" :initial-mode="round.mode" @back="leavePractice" />
  <section v-else class="books">
    <p v-if="error" role="alert">{{ error }} <button @click="load()">重新加载词书</button></p>
    <template v-if="!book">
      <header>
        <h1>我的词书</h1>
        <button class="primary" :disabled="busy" @click="trash=false; editing=true">＋ 新建词书</button>
      </header>
      <div class="card">
        <div class="bar">
          <button :aria-pressed="!trash" @click="trash=false">全部词书 {{ list.filter(b=>!b.trashed).length }}</button>
          <button :aria-pressed="trash" @click="trash=true">回收站 {{ list.filter(b=>b.trashed).length }}</button>
          <input v-if="active.length" type="search" placeholder="搜索词书名称" aria-label="搜索词书" v-model="query" />
          <select v-if="categories.length" v-model="category" aria-label="按分类筛选">
            <option value="">全部分类</option>
            <option v-for="name in categories" :key="name">{{ name }}</option>
          </select>
        </div>
        <div v-if="!filtered.length && !busy && !error" class="empty">
          <template v-if="!trash && !active.length">
            <span class="cover" aria-hidden="true">Aa</span>
            <h2>用自己的单词表开始学习</h2>
            <p>每行粘贴一个英文单词，离线补全音标、释义和可用例句。也可直接导入 Excel、TXT、CSV、Anki TSV 或 JSON。</p>
            <button class="primary" @click="editing=true">粘贴单词或导入文件</button>
          </template>
          <p v-else>{{ active.length ? '没有符合条件的词书' : '回收站为空' }}</p>
        </div>
        <article v-for="b in filtered" :key="b.id">
          <span class="cover" :style="{'--ink':colors[b.cover]}" aria-hidden="true">Aa</span>
          <div class="intro">
            <small>{{ b.category || '未分类' }} · {{ b.total }} 词 · {{ Math.ceil(b.total/b.unit_size) }} 单元</small>
            <h2>{{ b.title }}</h2>
            <small>已学 {{ b.learned }}/{{ b.total }} · 待复习 {{ b.due }} · {{ forecast(b) }}</small>
            <progress :value="b.learned" :max="b.total" aria-label="已学进度" />
          </div>
          <div class="bar">
            <button v-if="!trash" class="primary" :disabled="busy" @click="load(b.id)">{{ b.learned ? '继续学习' : '打开词书' }}</button>
            <button :disabled="busy" @click="move(b)">{{ trash ? '恢复词书' : '移入回收站' }}</button>
          </div>
        </article>
      </div>
      <p class="note">词书仅在当前档案中显示。移入回收站会保留学习进度，已加入复习中心的词卡仍按原计划复习。</p>
    </template>
    <template v-else>
      <header>
        <button :disabled="busy" @click="load()">← 我的词书</button>
        <div class="bar">
          <a :href="wordbooks.exportUrl(profileId,book.id)">导出 TSV</a>
          <button :disabled="busy" @click="editing=true">编辑词书</button>
        </div>
      </header>
      <div class="card">
        <div class="title">
          <span class="cover" :style="{'--ink':colors[book.cover]}" aria-hidden="true">Aa</span>
          <div class="intro">
            <small>{{ book.category || '未分类' }} · 共 {{ book.total }} 词 · {{ forecast(book) }}</small>
            <h1>{{ book.title }}</h1>
            <progress :value="book.learned" :max="book.total" aria-label="已学进度" />
            <small>已学 {{ book.learned }}　未学 {{ book.total-book.learned }}　已掌握 {{ book.mastered }}</small>
          </div>
        </div>
        <div class="plan-actions">
          <strong>今日新词 {{ book.today }} / {{ book.daily_goal }}</strong>
          <select v-model="method" aria-label="背诵方式">
            <option value="choice">看英文选中文</option><option value="spell">看中文拼英文</option>
            <option value="listen">听音辨词</option><option value="type">键盘跟打</option>
            <option value="cloze">例句填空</option>
          </select>
          <button class="primary" :disabled="busy || !remaining(book)" @click="practice('new')">
            {{ remaining(book) ? '学习新词 · ' + remaining(book) : book.learned === book.total ? '已学完' : '今日已达标' }}
          </button>
          <button :disabled="busy || !book.wrong" @click="practice('wrong')">错词强化 · {{ book.wrong }}</button>
          <button :disabled="busy || !book.due" @click="practice('review')">到期复习 · {{ book.due }}</button>
        </div>
        <p class="note">首次作答后加入复习中心。到期复习采用 FSRS 四档评分，复习间隔达到 21 天且最近练习无误计为已掌握。</p>
      </div>
      <div class="card vocabulary">
        <div class="bar">
          <select v-model.number="unit" aria-label="选择单元" @change="search=''">
            <option v-for="n in Math.ceil(book.total/book.unit_size)" :value="n" :key="n">第 {{ n }} 单元</option>
          </select>
          <input type="search" v-model="search" aria-label="搜索全书" placeholder="全书搜索单词或释义" />
          <button :disabled="busy || !browse.length" @click="practice('unit')">{{ search.trim() ? '练习搜索结果' : '练习本单元' }} · {{ browse.length }}</button>
        </div>
        <p v-if="search.trim() && browse.length===200" class="note">仅显示并练习前 200 个匹配词。</p>
        <p v-if="!browse.length">未找到匹配单词。</p>
        <div class="entry" v-for="w in browse" :key="w.id">
          <div><b lang="en">{{ w.word }}</b> <small>{{ w.phonetic }}</small></div>
          <div>{{ w.meaning || '暂无释义' }}<small v-if="w.example">{{ w.example }}</small></div>
          <small>{{ w.wrong ? '错词' : w.mastered ? '已掌握' : w.learned ? '已学' : '未学' }}{{ w.due ? ' · 待复习' : '' }}</small>
        </div>
      </div>
    </template>
    <p v-if="busy" role="status">正在加载词书…</p>
  </section>
</template>

<style scoped>
.books { color:var(--text);overflow-wrap:anywhere }
header,.bar,.plan-actions,.title,article { display:flex;align-items:center;gap:10px;flex-wrap:wrap }
header { justify-content:space-between;margin:0 0 16px }
h1,h2 { margin:3px 0;font-size:24px;line-height:1.4 }
h2 { font-size:20px }
small,.note { color:var(--muted);font-size:13px }
button,input,select,a { min-height:44px;min-width:0;max-width:100%;font:inherit;font-size:14px }
input,select,a { background:var(--surface);padding:10px 12px;border-radius:8px;border:1px solid var(--border);text-decoration:none;color:var(--text) }
input { margin-left:auto;flex:0 1 285px }
button[aria-pressed=true] { color:var(--primary-ink);background:var(--primary-soft);border-color:var(--primary);font-weight:600 }
.empty { text-align:center;max-width:520px;margin:48px auto;line-height:1.8 }
.empty .cover { margin:0 auto 20px }
.cover { --ink:#2456b6;display:grid;place-items:center;width:72px;height:98px;border-radius:3px 8px 8px 3px;background:linear-gradient(90deg,#0003 6%,#fff4 8%,transparent 12%),var(--ink);color:white;font:italic 30px Georgia,serif;box-shadow:0 3px 0 var(--border-strong) }
.intro { flex:1;min-width:0 }
.title,article { gap:18px }
article { border-top:1px solid var(--border);padding:18px 0;margin-top:16px }
progress { display:block;width:100%;max-width:420px;height:10px;margin:8px 0;accent-color:var(--primary) }
.plan-actions { margin:20px 0 0;border-top:1px solid var(--border);padding-top:16px }
.plan-actions strong { margin-right:auto }
.note { margin:12px 0 0 }
.vocabulary { margin-top:14px }
.vocabulary .bar { margin-bottom:14px }
.entry { display:grid;grid-template-columns:1fr 2fr minmax(95px,auto);gap:16px;align-items:center;padding:14px 0;border-top:1px solid var(--border);font-size:14px;white-space:pre-line }
.entry small { display:block }
.entry b { font:600 20px Georgia,serif }
[role=alert] { color:var(--danger) }
@media(max-width:680px){
  .card { padding:14px }
  .title,article { gap:12px }
  .bar { flex:1 0 100% }
  .bar>* { flex:auto }
  .bar input { flex:1 1 100% }
  .plan-actions>* { flex:1 1 42% }
  .entry { grid-template-columns:1fr auto;gap:6px }
  .entry>div:nth-child(2) { grid-row:2;grid-column:1/-1 }
  .cover { width:58px;height:82px }
}
</style>
