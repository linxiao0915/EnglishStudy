<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, type Textbook } from '../api/client'

const props = defineProps<{ profileId:string; book:Textbook }>()
const emit = defineEmits<{ cancel: []; saved: [] }>()
const title = ref(props.book.title)
const lines = ref<{text:string; translation:string}[]>([])
const error = ref('')
const busy = ref(false)
const page = ref(0)
const size = 25
onMounted(async () => {
  try {
    const {lesson} = await api.getLessonDetail(props.book.id,props.profileId)
    lines.value = (lesson.items[0].sentences || []).map(s => ({text:s.text, translation:s.translation || ''}))
  } catch(e) {
    error.value = e instanceof Error ? e.message : '无法读取教材'
  }
})
function merge(i:number) {
  const next = lines.value.splice(i+1,1)[0]
  lines.value[i].text += ' ' + next.text
  lines.value[i].translation += next.translation
}
async function save() {
  error.value = ''
  const clean = lines.value.flatMap(line => {
    const pieces = props.book.audio ? [line.text] : line.text.trim().split(/\r?\n+/)
    return pieces.map((text,i) => ({text:text.trim(), translation:i ? '' : line.translation.trim()}))
  })
  if (!title.value.trim() || clean.some(l => !l.text)) {
    error.value = '标题和英文原文不能为空。'
    return
  }
  if (!confirm('将更新所有可访问此教材的档案。原有完成记录会保留，调整句序可能改变断点和录音对应的内容。确认保存？')) return
  busy.value = true
  try {
    await api.editBook(props.profileId,props.book.id,title.value.trim(),props.book.revision,clean)
    emit('saved')
  } catch(e) {
    error.value = e instanceof Error ? e.message : '保存失败'
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="card editor">
    <h2>编辑教材</h2>
    <label>教材标题<input v-model="title" maxlength="120" /></label>
    <p>{{ book.audio ? '校对原声字幕时，每句的起止时间保持不变。' : '在原文中换行即可拆句，原译文保留在第一句。可合并相邻句子。' }}</p>
    <div v-for="(line,i) in lines.slice(page,page+size)" :key="page+i" class="pair">
      <strong>{{ page+i+1 }}</strong>
      <textarea :aria-label="'原文 ' + (page+i+1)" rows="3" v-model="line.text" />
      <textarea :aria-label="'译文 ' + (page+i+1)" rows="3" v-model="line.translation" placeholder="添加译文（可选）" />
      <button v-if="!book.audio && page+i+1 < lines.length" @click="merge(page+i)">合并下句</button>
    </div>
    <footer>
      <p v-if="error" role="alert">{{ error }}</p>
      <span v-if="lines.length > size">
        <button :disabled="!page" @click="page -= size">上一页</button>
        {{ page/size+1 }} / {{ Math.ceil(lines.length/size) }}
        <button :disabled="page+size >= lines.length" @click="page += size">下一页</button>
      </span>
      <button :disabled="busy" @click="emit('cancel')">取消</button>
      <button class="primary" :disabled="busy || !lines.length" @click="save">保存修改</button>
    </footer>
  </section>
</template>
<style scoped>
h2 { margin:0 0 14px }
input,textarea { display:block;width:100%;min-width:0;padding:10px;font:inherit;border:1px solid var(--border);border-radius:8px;resize:vertical }
.pair,footer { display:flex;align-items:center;gap:10px;padding:12px 0;border-top:1px solid var(--border) }
.pair button { flex:none }
footer { position:sticky;bottom:0;background:var(--surface);justify-content:flex-end;flex-wrap:wrap }
footer p { color:var(--danger);width:100% }
button { min-height:44px }
@media(max-width:700px){.pair { flex-direction:column;align-items:start }}
</style>
