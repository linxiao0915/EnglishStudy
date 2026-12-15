<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { buildTtsUrl, createSubmissionId, getAutoSpeak, getPreferredAccent, prefetchTts } from '../api/client'
import { wordbooks, type BookWord } from '../api/wordbooks'
import QwertyTypingBox from './QwertyTypingBox.vue'

const props = defineProps<{
  profileId: string
  bookId: string
  title: string
  words: BookWord[]
  pool: BookWord[]
  initialMode: string
}>()
const emit = defineEmits<{ back: [] }>()
const modes = {
  choice: '看英文选中文', spell: '看中文拼英文', listen: '听音辨词',
  type: '键盘跟打', cloze: '例句填空', review: 'FSRS 复习',
}
const ratings = { again: '忘了', hard: '困难', good: '记得', easy: '轻松' }
type Mode = keyof typeof modes
type Rating = keyof typeof ratings
type Attempt = { correct: boolean; rating: Rating | ''; submissionId: string }

const queue = shallowRef(props.initialMode === 'review' ? props.words.filter(w => w.due) : props.words)
const mode = ref<Mode>(Object.hasOwn(modes, props.initialMode) ? props.initialMode as Mode : 'choice')
const index = ref(0)
const current = computed(() => queue.value[index.value])
const errors = ref<BookWord[]>([])
const revealed = ref(false)
const typed = ref('')
const attempt = ref<Attempt>()
const busy = ref(false)
const failure = ref('')
const saved = computed(() => !!attempt.value && !busy.value && !failure.value)
const field = ref<HTMLInputElement>()
const nextButton = ref<HTMLButtonElement>()
const audioError = ref(false)
let audio: HTMLAudioElement | undefined
let disposed = false

function stop() {
  audio?.pause()
  audio = undefined
  audioError.value = false
}
function play() {
  stop()
  if (!current.value) return
  const player = new Audio(buildTtsUrl(current.value.word))
  audio = player
  player.play().catch(() => {
    if (player === audio) audioError.value = true
  })
}
function onPracticeKeydown(ev: KeyboardEvent): void {
  const tag = (ev.target as HTMLElement | null)?.tagName || ''
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || ev.ctrlKey || ev.metaKey || ev.altKey) return
  if (!current.value) return
  if (ev.key === 'r' || ev.key === 'R') {
    ev.preventDefault()
    play()
    return
  }
  if (task.value === 'review' && !revealed.value && ev.key === ' ') {
    ev.preventDefault()
    revealed.value = true
    return
  }
  if (task.value === 'review' && revealed.value && !attempt.value) {
    const ratingKeys: Record<string, Rating> = { '1': 'again', '2': 'hard', '3': 'good', '4': 'easy' }
    if (ratingKeys[ev.key]) {
      ev.preventDefault()
      submit(ratingKeys[ev.key] !== 'again', ratingKeys[ev.key])
    }
    return
  }
  if (!attempt.value && options.value.length && ['1', '2', '3', '4'].includes(ev.key)) {
    const opt = options.value[Number(ev.key) - 1]
    if (opt) {
      ev.preventDefault()
      choose(opt)
    }
  }
}
onMounted(() => window.addEventListener('keydown', onPracticeKeydown))
onBeforeUnmount(() => {
  disposed = true
  stop()
  window.removeEventListener('keydown', onPracticeKeydown)
})
watch(getPreferredAccent, stop)

function normalize(value: string) {
  return value.trim().replace(/\s+/g, ' ').replace(/[’‘]/g, "'").toLowerCase()
}

// 仅挖去完整目标词或短语，避免将 art 匹配到 article。
const blank = computed(() => {
  const card = current.value
  if (!card?.example || mode.value !== 'cloze') return ''
  const literal = card.word.trim().replace(/[.*+?^$()|[\]\\]/g, '\\$&')
    .replace(/['’‘]/g, "['’‘]").replace(/\s+/g, '\\s+')
  const result = card.example.replace(new RegExp('(?<![a-z0-9])' + literal + '(?![a-z0-9])', 'gi'), '_____')
  return result === card.example ? '' : result
})

// 从整本词书的随机起点抽取不同干扰项；同义释义只用一次。
const options = computed(() => {
  const card = current.value
  if (!card || (mode.value !== 'listen' && mode.value !== 'choice')) return []
  const key = mode.value === 'listen' ? 'word' : 'meaning'
  if (!card[key]) return []
  const list = [card[key]]
  const seen = new Set([normalize(card[key])])
  const count = props.pool.length
  const offset = Math.floor(Math.random() * count)
  for (let n = 0; n < count && list.length < 4; n++) {
    const candidate = props.pool[(offset + n) % count]
    const value = normalize(candidate[key])
    if (candidate.id === card.id || !value || seen.has(value)) continue
    list.push(candidate[key])
    seen.add(value)
  }
  if (list.length === 1) return []
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[list[i], list[j]] = [list[j], list[i]]
  }
  return list
})
const task = computed<Mode>(() => {
  if (!current.value) return mode.value
  if (mode.value === 'choice' && options.value.length) return 'choice'
  if (mode.value === 'cloze' && blank.value) return 'cloze'
  if (['choice', 'cloze', 'spell'].includes(mode.value)) return current.value.meaning ? 'spell' : 'type'
  return mode.value
})

watch([current, mode], async ([card]) => {
  stop()
  typed.value = ''
  attempt.value = undefined
  revealed.value = false
  if (!card) return
  prefetchTts(card.word)
  const nextCard = queue.value[index.value + 1]
  if (nextCard) prefetchTts(nextCard.word)
  if (getAutoSpeak() && ['listen', 'choice', 'type', 'review'].includes(task.value)) {
    play()
  }
  await nextTick()
  field.value?.focus()
}, { immediate: true })

function choose(value: string) {
  if (attempt.value) return
  typed.value = value
  submit(value === (task.value === 'listen' ? current.value.word : current.value.meaning))
}
function submit(correct: boolean, rating: Rating | '' = '') {
  if (attempt.value || !current.value) return
  attempt.value = { correct, rating, submissionId: createSubmissionId() }
  if (getAutoSpeak() && (task.value === 'spell' || task.value === 'cloze')) {
    play()
  }
  void save()
}
async function save() {
  const result = attempt.value
  const card = current.value
  if (!result || !card || busy.value) return
  busy.value = true
  failure.value = ''
  try {
    // 弱网重试使用同一个提交 ID，避免重复调度。
    await wordbooks.answer(props.profileId, props.bookId, card.id, result.correct, result.rating, result.submissionId)
    if (disposed) return
    if (!result.correct) errors.value.push(card)
  } catch (err) {
    failure.value = err instanceof Error ? err.message : '保存失败，请重试。'
  } finally {
    busy.value = false
  }
  if (saved.value) {
    await nextTick()
    nextButton.value?.focus()
  }
}
function repeat() {
  // 复习中的遗忘卡已由 FSRS 安排，随后的巩固只做练习。
  if (mode.value === 'review') mode.value = 'choice'
  queue.value = [...errors.value]
  errors.value = []
  index.value = 0
}
</script>

<template>
  <section class="practice card">
    <header>
      <button :disabled="busy" @click="emit('back')">← 返回词书</button>
      <h2>{{ title }}</h2>
      <span>{{ modes[mode] }} · {{ Math.min(queue.length, index + 1) }} / {{ queue.length }}</span>
    </header>
    <progress v-if="queue.length" :value="index + Number(saved)" :max="queue.length" aria-label="本轮进度" />

    <div v-if="current" class="body">
      <nav v-if="mode !== 'review'" aria-label="词书练习模式">
        <template v-for="(name,key) in modes" :key="key">
          <button v-if="key !== 'review'" :aria-pressed="mode === key" :disabled="!!attempt" @click="mode = key">{{ name }}</button>
        </template>
      </nav>
      <p v-if="task !== mode" class="hint">
        {{ mode === 'cloze' ? '本词没有可挖空的例句' : mode === 'choice' ? '可选释义不足' : '本词暂无释义' }}，改用{{ modes[task] }}。
      </p>
      <template v-if="task === 'spell' || task === 'cloze'">
        <h3 v-if="task === 'cloze'" lang="en">{{ blank }}</h3>
        <p class="definition">{{ current.meaning }}</p>
      </template>
      <div v-else class="term">
        <strong v-if="task !== 'listen'" lang="en">{{ current.word }}</strong>
        <button @click="play">{{ task === 'listen' ? '播放单词' : '听发音' }}</button>
      </div>
      <p v-if="audioError" role="alert">发音暂不可用，请点击播放重试。</p>

      <div v-if="options.length" class="options">
        <button v-for="value in options" :key="value" :disabled="!!attempt" @click="choose(value)"
          :class="{ selected: typed === value, right: attempt && value === (task === 'listen' ? current.word : current.meaning) }">
          {{ value }}
        </button>
      </div>
      <template v-else-if="task === 'type'">
        <p>{{ current.meaning }}</p>
        <div :inert="!!attempt">
          <QwertyTypingBox :key="current.id" :target-word="current.word" :hide-word="false" :completed="false"
            autofocus @completed="stats => submit(stats.mistakes === 0)" />
        </div>
      </template>
      <template v-else-if="task === 'review'">
        <button v-if="!revealed" class="primary" @click="revealed = true">显示答案</button>
      </template>
      <form v-else @submit.prevent="typed.trim() && submit(normalize(typed) === normalize(current.word))">
        <input ref="field" v-model="typed" :disabled="!!attempt" autocomplete="off" autocapitalize="off"
          spellcheck="false" aria-label="输入英文" :placeholder="task === 'listen' ? '听音写出英文' : '输入英文单词或短语'" />
        <button class="primary" :disabled="!!attempt || !typed.trim()">核对答案</button>
      </form>
      <button v-if="!attempt && task !== 'review'" class="skip" @click="submit(false)">不认识，查看答案</button>

      <div v-if="attempt || revealed" class="answer" aria-live="polite">
        <strong v-if="attempt" :class="attempt.correct ? 'ok' : 'miss'">
          {{ attempt.rating ? '本次评分 · ' + ratings[attempt.rating] : attempt.correct ? '回答正确' : '加入本轮错词' }}
        </strong>
        <div class="term">
          <b lang="en">{{ current.word }}</b>
          <span>{{ current.phonetic }}</span>
          <button v-if="task === 'spell' || task === 'cloze'" @click="play">听发音</button>
        </div>
        <p>{{ current.meaning || '暂无释义，可返回词书编辑补充。' }}</p>
        <p v-if="current.example">{{ current.example }}</p>
        <div v-if="task === 'review' && !attempt" class="ratings">
          <button v-for="(name, rating) in ratings" :key="rating" @click="submit(rating !== 'again', rating)">{{ name }}</button>
        </div>
        <p v-if="failure" role="alert">{{ failure }} <button @click="save">重新保存</button></p>
        <p v-else-if="busy">正在保存…</p>
        <button v-else-if="saved" class="primary" ref="nextButton" @click="index++">
          {{ index + 1 === queue.length ? '查看本轮结果' : '下一个' }}
        </button>
      </div>
    </div>
    <div v-else class="body">
      <h3>{{ queue.length ? '本轮完成' : '这组暂无可练习的词' }}</h3>
      <p v-if="queue.length">已练 {{ queue.length }} 个词，{{ mode === 'review' ? '忘了' : '错词' }} {{ errors.length }} 个。</p>
      <button v-if="errors.length" class="primary" @click="repeat">重练本轮错词</button>
      <button @click="emit('back')">回到词书</button>
    </div>
  </section>
</template>

<style scoped>
.practice { overflow-wrap:anywhere }
header,.term,.ratings,form { display:flex;align-items:center;flex-wrap:wrap;gap:10px }
header h2 { margin:0;flex:1;min-width:min(190px,100%);font-size:18px }
header span,.hint,.skip { color:var(--muted);font-size:14px }
progress { width:100%;height:10px;accent-color:var(--primary);margin-top:12px }
.body { max-width:660px;margin:24px auto 8px;text-align:center }
nav { display:flex;flex-wrap:wrap;justify-content:center;gap:6px;margin-bottom:22px }
nav button { color:var(--muted);font-size:14px;padding:6px 10px }
nav button[aria-pressed=true] { color:var(--primary-ink);background:var(--primary-soft);border-color:var(--primary) }
.term,form { justify-content:center;margin-bottom:14px }
.term strong { color:var(--text);font:600 36px Georgia,serif }
.term b,.definition,h3 { font-size:20px;margin:0 }
.term span { color:var(--muted) }
button,input { min-height:44px;max-width:100% }
input { min-width:0;flex:1 1 220px;font:inherit;padding:9px 12px;border-radius:8px;border:1px solid var(--border) }
.options { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px }
.options button { padding:14px;text-align:left }
.options button:disabled { opacity:1 }
.selected { border-color:var(--danger);background:var(--danger-soft) }
.right { border-color:var(--success);background:var(--success-soft) }
.ok { color:var(--success) }
.miss,[role=alert] { color:var(--danger) }
.skip { margin-top:8px;border:none }
.answer { margin-top:16px;padding:16px;border-top:1px solid var(--border);background:var(--surface-subtle) }
.answer .term,.definition { margin:10px 0 16px }
.ratings button { flex:1 1 80px }
@media(max-width:550px){
  .options { grid-template-columns:1fr }
  .ratings button { flex-basis:40% }
  .body { margin-top:12px }
  .term strong { font-size:29px }
}
</style>
