<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, libraryUrl, type Textbook } from '../api/client'
import CreatorView from './CreatorView.vue'
import TextbookEditor from '../components/TextbookEditor.vue'

const props = defineProps<{ profileId: string; allowedStages: string[] }>()
const emit = defineEmits<{ open: [id: string, mode: string] }>()
const modes: Record<string,string> = {
  read: '精读', listen: '精听', dictation: '听写', shadow: '跟读', words: '单词提取', quiz: '阅读理解',
}
const books = ref<Textbook[]>([])
const creating = ref(false)
const editing = ref<Textbook>()
const message = ref('')
const error = ref('')
const pending = ref(false)
const ready = ref(false)
const tab = ref('全部')
const query = ref('')
const stage = ref('')
const folder = ref('')
const file = ref<HTMLInputElement>()
const expanded = ref('')
const targetFolder = ref('')
const active = computed(() => books.value.filter(b => !b.trashed))
const shelves = computed(() => ({
  全部: active.value,
  收藏: active.value.filter(b => b.favorite),
  回收站: books.value.filter(b => b.trashed),
}))
const folders = computed(() => [...new Set(active.value.map(b => b.folder).filter(Boolean))].sort())
const visible = computed(() => shelves.value[tab.value as keyof typeof shelves.value].filter(b =>
  (!stage.value || b.stage === stage.value) && (!folder.value || b.folder === folder.value) &&
  [b.title,b.folder,b.stage,b.audio ? '音频' : '文章'].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())
))
function selectTab(name: string) {
  tab.value = name
  query.value = stage.value = folder.value = expanded.value = ''
}
async function update(fn?: () => Promise<unknown>) {
  if (pending.value) return
  pending.value = true
  message.value = error.value = ''
  try {
    await fn?.()
    books.value = await api.library(props.profileId)
    ready.value = true
    if (!folders.value.includes(folder.value)) folder.value = ''
  } catch (e) {
    error.value = e instanceof Error ? e.message : '教材库加载失败'
  } finally {
    pending.value = false
  }
}
function organize(b: Textbook, change: Parameters<typeof api.organize>[2]) {
  update(async () => {
    await api.organize(props.profileId, b.id, change)
    expanded.value = ''
    if (change.trashed !== undefined) message.value = change.trashed ? '已移入回收站，可随时恢复。' : '已恢复到教材库。'
    if (change.folder !== undefined) {
      folder.value = ''
      message.value = change.folder.trim() ? '已移入文件夹「' + change.folder.trim() + '」' : '已移出文件夹。'
    }
  })
}
function importZip() {
  const archive = file.value?.files?.[0]
  if (!archive || !file.value) return
  file.value.value = ''
  update(async () => {
    await api.importBook(props.profileId, archive)
    selectTab('全部')
    message.value = '已导入为独立教材，原教材未被覆盖。'
  })
}
function progress(b: Textbook) {
  return b.item_count ? Math.min(100, Math.round(100 * b.done / b.item_count)) : 0
}
onMounted(() => update())
</script>

<template>
  <section v-if="creating">
    <button class="back" @click="creating = false">← 返回我的教材</button>
    <CreatorView :profile-id="profileId" :allowed-stages="allowedStages" @created-lesson="id => emit('open', id, '')" />
  </section>
  <TextbookEditor v-else-if="editing" :book="editing" :profile-id="profileId"
    @cancel="editing = undefined" @saved="editing = undefined; expanded = ''; update()" />
  <section v-else class="library">
    <header>
      <h1>我的教材</h1>
      <div class="actions">
        <input hidden type="file" ref="file" accept=".zip" @change="importZip" />
        <button :disabled="pending" @click="file?.click()">导入教材包</button>
        <button class="primary" :disabled="pending" @click="creating = true">＋ 新建教材</button>
      </div>
    </header>
    <div class="shelf card">
      <nav aria-label="教材分类">
        <button v-for="(list, name) in shelves" :key="name" :aria-pressed="tab === name"
          @click="selectTab(name)">{{ name }} <small>{{ list.length }}</small></button>
      </nav>
      <div class="filters">
        <input type="search" v-model="query" aria-label="搜索教材" placeholder="搜索教材名称、文件夹或类型" />
        <select v-model="stage" aria-label="学段"><option value="">全部学段</option>
          <option v-for="s in allowedStages" :key="s" :value="s">{{ s.toUpperCase() }}</option>
        </select>
        <select v-if="tab !== '回收站'" v-model="folder" aria-label="文件夹"><option value="">全部文件夹</option>
          <option v-for="name in folders" :key="name">{{ name }}</option>
        </select>
      </div>
      <p v-if="error" role="alert">{{ error }} <button @click="update()">刷新列表</button></p>
      <p v-if="message || pending" role="status">{{ pending ? '正在更新教材库…' : message }}</p>
      <p v-if="ready && !visible.length" class="empty">
        <template v-if="stage || folder || query">没有符合条件的教材。<button @click="selectTab(tab)">清除筛选</button></template>
        <template v-else-if="tab === '全部'">还没有教材。点击「新建教材」粘贴文章或上传音频，已有 ZIP 教材包可直接导入。</template>
        <template v-else>{{ tab === '收藏' ? '点击教材旁的星标，即可收藏并置顶。' : '回收站为空。' }}</template>
      </p>
      <article v-for="b in visible" :key="b.id">
        <div class="row">
          <div class="cover" aria-hidden="true" :class="{audio:b.audio}">
            <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
              <path v-if="b.audio" d="M3 10v4m4-8v12m5-16v20m5-15v10m4-7v4"/>
              <path v-else d="M5 6h14M5 11h14M5 16h8"/>
            </svg>
            {{ b.stage.toUpperCase() }}
          </div>
          <div class="info">
            <div class="meta">{{ b.audio ? '原声音频' : '英文文章' }} · {{ b.sentence_count }} 句{{ b.folder ? '　/　' + b.folder : '' }}</div>
            <h2>{{ b.title }}</h2>
            <div class="meta">{{ b.visits }} 次学习 {{ b.mode ? ' · 上次' + modes[b.mode] + ' · 第 ' + (b.position+1) + ' 句' : '' }}</div>
          </div>
          <div class="progress" title="完成篇章和核心句听写各占一半">
            任务完成 {{ progress(b) }}% · {{ b.done }}/{{ b.item_count }}
            <progress :value="progress(b)" max="100" aria-label="课包任务完成度" />
          </div>
          <div class="actions">
            <button v-if="b.trashed" :disabled="pending" @click="organize(b,{trashed:false})">恢复教材</button>
            <template v-else>
              <button class="star" :aria-label="b.favorite ? '取消收藏' : '收藏置顶'" :aria-pressed="b.favorite"
                :disabled="pending" @click="organize(b,{favorite:!b.favorite})">{{ b.favorite ? '★' : '☆' }}</button>
              <button class="primary" @click="emit('open',b.id,'')">{{ b.visits || b.done ? '继续学习' : '开始学习' }}</button>
              <button :aria-expanded="expanded === b.id" @click="expanded = expanded === b.id ? '' : b.id; targetFolder = b.folder">
                {{ expanded === b.id ? '收起' : '管理' }}
              </button>
            </template>
          </div>
        </div>
        <div v-if="!b.trashed" class="modes">
          <button v-for="(name, mode) in modes" :key="mode" @click="emit('open',b.id,mode)">{{ name }}</button>
        </div>
        <div v-if="expanded === b.id && !b.trashed" class="tools">
          <form @submit.prevent="organize(b,{folder:targetFolder})">
            <input v-model="targetFolder" list="folders" maxlength="60" aria-label="文件夹名称" placeholder="新建或选择文件夹，留空移出" />
            <button :disabled="pending">保存分类</button>
          </form>
          <button @click="editing = b">编辑教材</button>
          <a :href="libraryUrl(profileId,b.id,'/export')" :download="b.title + '.zip'">导出 ZIP</a>
          <button class="danger" :disabled="pending" @click="organize(b,{trashed:true})">移入回收站</button>
        </div>
      </article>
    </div>
    <datalist id="folders"><option v-for="name in folders" :key="name" :value="name" /></datalist>
    <footer>篇章学习和核心句听写各占 50%。教材按学段共享，收藏、分类、学习记录和回收站仅对当前档案生效。导出包只包含教材内容和原声音频。</footer>
  </section>
</template>

<style scoped>
.library { --ink:var(--text); --slate:var(--muted); --mist:var(--surface-subtle); --gold:var(--warning); --teal:#0d9488; color:var(--ink); }
header,.actions,.filters,nav,.modes,.tools,form { display:flex;align-items:center;gap:8px;flex-wrap:wrap }
header { justify-content:space-between;margin:4px 0 18px }
h1,h2 { margin:0;font-weight:700;overflow-wrap:anywhere }
h1 { font-size:26px }
h2 { font-size:19px;line-height:1.4;margin:4px 0 }
button,input,select,a { font-size:14px;min-height:44px;min-width:0;max-width:100% }
input,select,a { padding:9px 12px;background:var(--surface);border:1px solid var(--border);border-radius:8px;color:var(--text);text-decoration:none }
a:hover { color:var(--primary-ink) }
.back { margin-bottom:14px }
.shelf { padding:0 22px }
nav { border-bottom:1px solid var(--border);gap:24px }
nav button,.modes button,.star { border:0;background:transparent;padding:0 3px;color:var(--slate) }
nav button { padding:14px 2px;border-bottom:3px solid transparent;border-radius:0;font-size:16px }
nav button[aria-pressed=true] { border-color:var(--primary);color:var(--primary-ink);font-weight:bold }
nav small { font-variant-numeric:tabular-nums }
.filters { margin:16px 0 }
.filters input { flex:1;min-width:min(100%,225px);background:var(--mist) }
.filters select { flex:0 1 155px }
article { border-top:1px solid var(--border);padding:20px 0 8px }
.row { display:grid;grid-template-columns:68px minmax(0,1fr) 125px auto;gap:20px;align-items:center }
.cover { display:grid;place-content:center;justify-items:center;gap:7px;border-radius:3px 7px 7px 3px;color:white;font:600 12px Georgia,serif;background:linear-gradient(90deg,#153779 7%,#5275b8 8%,#2856ac 12%,#254585);height:88px;box-shadow:0 3px 0 var(--border-strong) }
.audio { background:linear-gradient(90deg,#08534e 7%,#5aa49b 8%,var(--teal) 12%,#11554c) }
.meta,footer,.progress { font-size:13px;color:var(--slate);overflow-wrap:anywhere }
progress { width:100%;display:block;height:10px;accent-color:var(--primary);margin-top:4px }
.star { font-size:24px;min-width:44px }
.star[aria-pressed=true] { color:var(--gold) }
.modes { margin:6px 0 0 85px;gap:18px }
.modes button { color:var(--primary-ink);font-weight:600 }
.modes button:hover { text-decoration:underline }
.tools { background:var(--mist);padding:12px;border-radius:8px;margin-bottom:10px }
form { flex:1;min-width:min(100%,320px) }
form input { flex:1 }
footer { margin:14px 0 }
.empty { text-align:center;padding:44px 0;color:var(--slate) }
[role=alert] { color:var(--danger) }
[role=status] { color:var(--teal) }
@media(max-width:850px){
 .row { grid-template-columns:62px minmax(0,1fr);gap:10px 14px }
 .row .actions,.progress { grid-column:1/-1 }
 .modes { margin-left:0;gap:4px;justify-content:space-between }
 .shelf { padding:0 14px }
 .filters input { flex-basis:100% }
 .filters select { flex:1 1 40% }
 nav { gap:14px }
 .actions .primary { flex:1 }
 .tools { padding:8px }
 .tools button,.tools a { padding:8px }
 .modes button { flex:1 0 28% }
}
</style>
