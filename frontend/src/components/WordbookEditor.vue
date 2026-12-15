<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { wordbooks, type BookDetail, type WordInput } from '../api/wordbooks'

const props = defineProps<{ profileId: string; book?: BookDetail }>()
const emit = defineEmits<{ cancel: []; saved: [id: string] }>()
const colors = {
  blue: ['海蓝', '#2456b6'], teal: ['青绿', '#08786d'], amber: ['琥珀', '#9c5406'],
  violet: ['紫罗兰', '#7048b2'], rose: ['玫红', '#ac3856'],
}
const title = ref(props.book?.title ?? '')
const category = ref(props.book?.category ?? '')
const cover = ref(props.book?.cover ?? 'blue')
const unitSize = ref(props.book?.unit_size ?? 20)
const daily = ref(props.book?.daily_goal ?? 10)
const text = ref('')
const upload = ref<HTMLInputElement>()
const previewList = ref<HTMLElement>()
const message = ref('')
const error = ref('')
const busy = ref<'' | 'preview' | 'save'>('')
const limit = 10000
const pageSize = 15
const page = ref(0)
const search = ref('')
const missingOnly = ref(false)
const normalize = (s: string) => s.trim().toLowerCase().replace(/\s+/g, ' ')
const copyWord = ({word, phonetic, meaning, example}: WordInput): WordInput => ({
  word: word.trim(), phonetic: phonetic.trim(), meaning: meaning.trim(), example: example.trim(),
})
const entries = ref<WordInput[]>(props.book?.words.map(copyWord) ?? [])
const missing = computed(() => entries.value.filter(row => !row.meaning.trim()).length)
// 用筛选时的结果，校对释义或拼写时保留当前行，避免首字输入即失焦。
const indices = ref<number[]>([])
watch([search, missingOnly, () => entries.value.length], () => {
  const q = normalize(search.value)
  const matches: number[] = []
  entries.value.forEach((row, i) => {
    if (missingOnly.value && row.meaning.trim()) return
    if (!q || normalize(row.word).includes(q) || row.meaning.toLowerCase().includes(q)) matches.push(i)
  })
  indices.value = matches
}, { immediate: true })
const pages = computed(() => Math.ceil(indices.value.length / pageSize))
const shown = computed(() => indices.value.slice(page.value * pageSize, (page.value + 1) * pageSize))
watch([search, missingOnly], () => { page.value = 0 }, { flush: 'sync' })
watch(pages, count => { page.value = Math.min(page.value, Math.max(0, count - 1)) })

function locate(index: number) {
  search.value = ''
  missingOnly.value = false
  page.value = Math.floor(index / pageSize)
  nextTick(() => previewList.value?.querySelector<HTMLInputElement>('[data-row="' + index + '"]')?.focus())
}
function addBlank() {
  entries.value.push({word:'', phonetic:'', meaning:'', example:''})
  locate(entries.value.length - 1)
}
function pickFile() {
  const file = upload.value?.files?.[0]
  if (!file || !upload.value) return
  upload.value.value = ''
  preview(file)
}
async function preview(file?: File) {
  if (busy.value) return
  message.value = error.value = ''
  const source = file ?? new File([text.value], 'words.txt', {type: 'text/plain'})
  if (source.size > 10 * 1024 * 1024) {
    error.value = '单次最多导入 10 MB，请拆分后重试。'
    return
  }
  busy.value = 'preview'
  try {
    const result = await wordbooks.preview(props.profileId, source)
    const known = new Set(entries.value.map(row => normalize(row.word)))
    const added = result.words.filter(row => {
      const key = normalize(row.word)
      if (known.has(key)) return false
      known.add(key)
      return true
    })
    if (entries.value.length + added.length > limit) {
      error.value = '合并后超过 10,000 词，本次未追加。请拆分为多本词书。'
      return
    }
    const duplicates = result.duplicates + result.words.length - added.length
    message.value = '本次新增 ' + added.length + ' 词，去重 ' + duplicates + ' 词，跳过 ' + result.skipped + ' 行。'
    if (!added.length) {
      if (!file && duplicates && !result.skipped) text.value = ''
      return
    }
    const first = entries.value.length
    entries.value.push(...added)
    if (file && !title.value.trim()) title.value = file.name.replace(/\.[^.]+$/, '').slice(0, 80)
    if (!file) text.value = ''
    search.value = ''
    missingOnly.value = false
    page.value = Math.floor(first / pageSize)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '词表解析失败，请检查文件内容。'
  } finally {
    busy.value = ''
  }
}
async function save() {
  if (busy.value) return
  error.value = ''
  if (!title.value.trim()) {
    error.value = '请填写词书名称。'
    return
  }
  if (![unitSize.value, daily.value].every(n => Number.isInteger(n) && n >= 1 && n <= 200)) {
    error.value = '每单元词数和每日新词均需填写 1 至 200 的整数。'
    return
  }
  if (text.value.trim()) {
    error.value = '还有未加入预览的内容，请先解析或清空粘贴框。'
    return
  }
  if (!entries.value.length) {
    error.value = '请先导入或添加至少一个单词。'
    return
  }
  const unique = new Set<string>()
  const words = entries.value.map(copyWord)
  for (const [i, row] of words.entries()) {
    const key = normalize(row.word)
    if (!key || unique.has(key)) {
      error.value = '第 ' + (i + 1) + ' 条' + (key ? '与前面的单词重复。' : '缺少英文单词。')
      locate(i)
      return
    }
    unique.add(key)
  }
  const removed = props.book?.words.filter(row => !unique.has(normalize(row.word))).length
  if (removed && !confirm('将从本书移出 ' + removed + ' 个原词条，已加入复习中心的词卡仍会保留。确认保存？')) return
  busy.value = 'save'
  try {
    const result = await wordbooks.save(props.profileId, props.book?.id ?? '', {
      title: title.value.trim(), category: category.value.trim(), cover: cover.value,
      unit_size: unitSize.value, daily_goal: daily.value, revision: props.book?.revision ?? 0, words,
    })
    emit('saved', result.id)
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存词书失败'
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section class="card wordbook-editor">
    <h2>{{ book ? '编辑词书' : '新建词书' }}</h2>
    <fieldset :disabled="!!busy">
      <div class="settings">
        <label>词书名称<input v-model="title" maxlength="80" placeholder="例如 雅思听力核心词" /></label>
        <label>分类<input v-model="category" maxlength="40" placeholder="选填，如雅思" /></label>
        <label>每单元词数<input type="number" min="1" max="200" v-model.number="unitSize" /></label>
        <label>每日新词<input type="number" min="1" max="200" v-model.number="daily" /></label>
      </div>
      <div class="bar colors">
        封面颜色
        <button v-for="([label, color], name) in colors" :key="name" :aria-label="label" :title="label"
          :aria-pressed="cover === name" :style="{ '--swatch': color }" @click="cover = name">
          {{ cover === name ? '✓' : '' }}
        </button>
      </div>
      <h3>{{ book ? '追加单词' : '导入单词' }}</h3>
      <p>每行粘贴一个英文单词，自动从本地词典补全音标和释义。也可按「单词、音标、释义、例句」分列，用制表符隔开。</p>
      <textarea v-model="text" rows="4" placeholder="apple&#10;abandon&#10;opportunity" aria-label="粘贴单词" />
      <div class="bar">
        <button :disabled="!text.trim()" class="primary" @click="preview()">解析并预览</button>
        <input ref="upload" type="file" hidden accept=".txt,.csv,.tsv,.json,.xls,.xlsx" @change="pickFile" />
        <button @click="upload?.click()">选择文件</button>
        <small>TXT、CSV、Anki TSV、JSON、Excel (.xls / .xlsx，首张工作表) · 单次 10 MB，每本最多 10,000 词</small>
      </div>
      <p role="status" v-if="busy === 'preview' || message">{{ busy === 'preview' ? '正在解析并查询离线词典…' : message }}</p>
      <div class="bar tools">
        <h3>词条预览 · {{ entries.length }} 词</h3>
        <input type="search" v-model="search" aria-label="搜索词条" placeholder="查找单词或释义" />
        <label><input type="checkbox" v-model="missingOnly"/> 缺释义 ({{ missing }})</label>
        <button :disabled="entries.length >= limit" @click="addBlank">＋ 添加单词</button>
      </div>
      <p v-if="!shown.length">{{ entries.length ? '暂无匹配的单词。' : '解析后可逐条编辑，保存词书后生效。' }}</p>
      <div ref="previewList">
        <div class="entry" v-for="i in shown" :key="i">
          <span>{{ i + 1 }}</span>
          <input v-model="entries[i].word" :data-row="i" :aria-label="'单词 ' + (i + 1)" maxlength="150" placeholder="单词" />
          <input v-model="entries[i].phonetic" :aria-label="'音标 ' + (i + 1)" maxlength="200" placeholder="音标" />
          <textarea v-model="entries[i].meaning" :aria-label="'释义 ' + (i + 1)" rows="2" maxlength="2000" placeholder="待补充释义" />
          <textarea v-model="entries[i].example" :aria-label="'例句 ' + (i + 1)" rows="2" maxlength="600" placeholder="例句" />
          <button class="danger" @click="entries.splice(i, 1)">移出</button>
        </div>
      </div>
      <div class="bar pager" v-if="pages > 1">
        <button :disabled="!page" @click="page--">上一页</button>
        {{ page + 1 }} / {{ pages }}
        <button :disabled="page + 1 >= pages" @click="page++">下一页</button>
      </div>
    </fieldset>
    <footer class="bar">
      <span role="alert" v-if="error">{{ error }}</span>
      <small v-if="entries.length && unitSize > 0 && daily > 0">
        {{ entries.length }} 词 · {{ Math.ceil(entries.length/unitSize) }} 单元 · 从头学约 {{ Math.ceil(entries.length/daily) }} 天
      </small>
      <button :disabled="!!busy" @click="emit('cancel')">取消</button>
      <button class="primary" :disabled="!!busy" @click="save">{{ busy === 'save' ? '保存中…' : '保存词书' }}</button>
    </footer>
  </section>
</template>

<style scoped>
.wordbook-editor { color:var(--text);font-size:14px;overflow-wrap:anywhere }
fieldset { border:none;margin:0;padding:0;min-width:0 }
h2 { margin:0 0 14px;font-size:22px }
h3 { margin:0;font-size:17px }
p,small,.entry span { color:var(--muted);font-size:13px;margin:8px 0 }
[role=status] { color:var(--success) }
[role=alert] { flex-basis:100%;color:var(--danger) }
input:not([type=checkbox]),textarea { border:1px solid var(--border);border-radius:8px;color:inherit;padding:9px 10px;width:100%;min-width:0;font:inherit;min-height:44px }
textarea { resize:vertical;vertical-align:top }
button { min-height:44px }
.settings { display:grid;grid-template-columns:2fr 1.4fr 1fr 1fr;gap:12px }
.settings label { min-width:0;display:grid;gap:4px }
.bar { display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-top:10px }
.colors { margin-bottom:18px;gap:2px }
.colors button { width:44px;padding:0;background:radial-gradient(circle,var(--swatch) 49%,transparent 51%);color:var(--on-action);font-size:19px;border:none }
.colors button:hover { background-color:var(--bg) }
.tools { border-top:1px solid var(--border);padding:16px 0 10px;margin-top:16px }
.tools h3,footer small { margin-right:auto }
.tools input[type=search] { max-width:220px }
.entry { display:grid;grid-template-columns:38px 1fr 1fr 1.4fr 1.6fr auto;align-items:start;gap:8px;padding:10px 0;border-top:1px solid var(--border) }
.pager { justify-content:center }
footer { position:sticky;bottom:0;padding:10px 0;background:var(--surface);border-top:1px solid var(--border);justify-content:flex-end }
@media(max-width:760px) {
  .settings { grid-template-columns:repeat(2,minmax(0,1fr)) }
  .tools h3,.tools input[type=search],footer small { flex-basis:100%;max-width:none }
  .entry { grid-template-columns:repeat(2,minmax(0,1fr));align-items:center }
  .entry button { grid-row:1;grid-column:2;justify-self:end }
  .entry textarea { grid-column:1/-1 }
  .colors { gap:0 }
  .colors button { width:40px }
}
</style>
