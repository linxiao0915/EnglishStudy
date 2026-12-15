<script setup lang="ts">
/**
 * 网页端「自制教材导入工坊」视图（对标 Enjoy App / Lute-v3 Bring Your Own Content）。
 * 支持：1）粘贴任意英文外刊/真题/学校课文一键建课；
 *       2）上传 .mp3/.wav/.m4a 音频（有字幕贴 SRT，无字幕自动调用本机离线 faster-whisper 转写生成精听课包）。
 */
import { computed, ref, watch, onBeforeUnmount } from 'vue'
import { api } from '../api/client'

const props = defineProps<{
  profileId: string
  allowedStages: string[]
}>()

const emit = defineEmits<{
  createdLesson: [lessonId: string]
}>()

const mode = ref<'text' | 'audio' | 'ebook'>('text')
const stage = ref(props.allowedStages[0] || 'cet4')
const title = ref('')
const textContent = ref('')
const audioFile = ref<File | null>(null)
const srtText = ref('')
const ebookFile = ref<File | null>(null)
const chapters = ref<Array<{ index: number; title: string; char_count: number; preview: string }>>([])
const selectedChapter = ref(0)
const preview = computed(() => {
  if (mode.value === 'text') {
    return textContent.value.split(/(?<=[.!?])\s+|(?<=[a-z][.!?])(?=[A-Z])|\r?\n+/).map(s => s.trim()).filter(Boolean)
  }
  return srtText.value.trim().split(/\r?\n[ \t]*\r?\n+/).filter(s => s.includes('-->'))
    .map(block => block.slice(block.indexOf('-->')).split(/\r?\n/).slice(1).join(' '))
})
const sourceAudio = ref('')
const busy = ref(false)
function clearAudioPreview(): void {
  if (sourceAudio.value) URL.revokeObjectURL(sourceAudio.value)
  sourceAudio.value = ''
}
onBeforeUnmount(clearAudioPreview)

const statusMsg = ref('')
const errorMsg = ref('')

watch(
  () => props.allowedStages,
  (list) => {
    if (list.length > 0 && !list.includes(stage.value)) {
      stage.value = list[0]
    }
  },
  { immediate: true },
)

function onPickAudio(ev: Event): void {
  const input = ev.target as HTMLInputElement
  clearAudioPreview()
  audioFile.value = input.files?.[0] ?? null
  if (audioFile.value) sourceAudio.value = URL.createObjectURL(audioFile.value)
}

function onPickSrt(ev: Event): void {
  const input = ev.target as HTMLInputElement
  const f = input.files?.[0]
  if (!f) return
  f.text().then((content) => {
    srtText.value = content
  })
}

async function submitTextPack(): Promise<void> {
  if (!title.value.trim() || !textContent.value.trim()) {
    errorMsg.value = '请填写课程标题并粘贴至少一句英文正文。'
    return
  }
  if (textContent.value.length > 150000) {
    errorMsg.value = '单次最多导入 150,000 个字符，请拆为多个课包。'
    return
  }
  busy.value = true
  errorMsg.value = ''
  statusMsg.value = '正在分句并匹配 77 万词 ECDICT 高频考点词...'
  try {
    const res = await api.createCustomTextPack({
      profile_id: props.profileId,
      title: title.value.trim(),
      stage: stage.value,
      text: textContent.value,
    })
    statusMsg.value = `创建成功！共切分 ${res.sentence_count} 句，提取 ${res.keyword_count} 个重点词，即将进入课程...`
    emit('createdLesson', res.lesson_id)
  } catch (err) {
    statusMsg.value = ''
    errorMsg.value = err instanceof Error ? err.message : '创建文章课包失败'
  } finally {
    busy.value = false
  }
}

async function submitAudioPack(): Promise<void> {
  if (!title.value.trim() || !audioFile.value) {
    errorMsg.value = '请填写课程标题并选择一个音频文件（.mp3 / .wav / .m4a）。'
    return
  }
  busy.value = true
  errorMsg.value = ''
  statusMsg.value = srtText.value.trim()
    ? '正在解析 SRT 字幕并生成精听课包...'
    : '正在调用本机离线 faster-whisper 自动识别音频生成英文字幕（全程本地运行）...'
  try {
    const res = await api.createCustomAudioPack({
      profileId: props.profileId,
      title: title.value.trim(),
      stage: stage.value,
      srtText: srtText.value,
      audioFile: audioFile.value,
    })
    statusMsg.value = `创建成功（${res.source_mode}，共 ${res.sentence_count} 句）！`
    emit('createdLesson', res.lesson_id)
  } catch (err) {
    statusMsg.value = ''
    errorMsg.value = err instanceof Error ? err.message : '创建音频精听课包失败'
  } finally {
    busy.value = false
  }
}

async function onPickEbook(ev: Event): Promise<void> {
  const input = ev.target as HTMLInputElement
  const f = input.files?.[0]
  if (!f) return
  ebookFile.value = f
  chapters.value = []
  selectedChapter.value = 0
  errorMsg.value = ''
  statusMsg.value = '正在解析电子书分章...'
  try {
    const res = await api.previewEbook(props.profileId, f)
    chapters.value = res.chapters
    statusMsg.value = `已解析 ${res.chapters.length} 章，请选择要导入的章节。`
  } catch (err) {
    statusMsg.value = ''
    errorMsg.value = err instanceof Error ? err.message : '解析电子书失败'
  }
}

async function submitEbookChapter(): Promise<void> {
  if (!title.value.trim() || !ebookFile.value) {
    errorMsg.value = '请填写课程标题并选择电子书文件。'
    return
  }
  const ch = chapters.value.find((c) => c.index === selectedChapter.value)
  if (!ch) {
    errorMsg.value = '请选择要导入的章节。'
    return
  }
  busy.value = true
  errorMsg.value = ''
  statusMsg.value = `正在将「${ch.title}」生成互动课包...`
  try {
    const res = await api.importEbookChapter({
      profileId: props.profileId,
      title: title.value.trim(),
      stage: stage.value,
      chapterIndex: ch.index,
      file: ebookFile.value,
    })
    statusMsg.value = `导入成功（共 ${res.sentence_count} 句，提取 ${res.keyword_count} 个重点词）！`
    emit('createdLesson', res.lesson_id)
  } catch (err) {
    statusMsg.value = ''
    errorMsg.value = err instanceof Error ? err.message : '导入电子书章节失败'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="creator-page">
    <section class="card">
      <h2>新建教材</h2>
      <p class="sub">
        无论是孩子的学校新课文，还是您的剑桥雅思 / TED / 外刊素材，粘贴文本或选择本地音频即可建课。文章按句朗读，音频保留原声时间轴，支持单句循环和留白跟读。
      </p>

      <fieldset :disabled="busy">
      <div class="tab-row">
        <button type="button" :class="{ primary: mode === 'text' }" @click="mode = 'text'">
          📄 粘贴英文文章 / 课文建课
        </button>
        <button type="button" :class="{ primary: mode === 'audio' }" @click="mode = 'audio'">
          🎧 上传音频建精听课（支持无字幕 Whisper 离线自动生成字幕）
        </button>
        <button type="button" :class="{ primary: mode === 'ebook' }" @click="mode = 'ebook'">
          📚 导入电子书 / 文档（.epub / .txt / .md）分章建课
        </button>
      </div>

      <div class="form-grid">
        <label>
          课程标题：
          <input
            v-model="title"
            maxlength="120"
            type="text"
            placeholder="例如：五年级 Unit 4 课文 / 剑雅18 Test 2 Section 4"
          />
        </label>

        <label>
          归属学段（仅限当前档案允许学段）：
          <select v-model="stage">
            <option v-for="s in allowedStages" :key="s" :value="s">{{ s.toUpperCase() }}</option>
          </select>
        </label>
      </div>

      <template v-if="mode === 'text'">
        <textarea
          v-model="textContent"
          rows="8"
          class="text-area"
          placeholder="在此粘贴任意英文段落、真题阅读或学校英语课文..."
        />
        <small>按句末标点和换行分句。可编辑原文调整分句，已输入 {{ textContent.length.toLocaleString() }} / 150,000 字符。</small>
      </template>

      <template v-else-if="mode === 'audio'">
        <div class="upload-box">
          <label>
            <strong>第 1 步：选择本地音频文件（.mp3 / .wav / .m4a / .webm）</strong>
            <input type="file" accept=".mp3,.wav,.m4a,.webm,.ogg,audio/*" @change="onPickAudio" />
          </label>
          <audio v-if="sourceAudio" :src="sourceAudio" controls preload="metadata" />
          <label>
            <strong>第 2 步（可选）：上传 .srt 字幕文件，或留空由本机 faster-whisper 离线自动转写生成字幕</strong>
            <input type="file" accept=".srt,text/plain" @change="onPickSrt" />
          </label>
          <textarea
            v-model="srtText"
            rows="4"
            class="text-area"
            placeholder="（可选）也可直接在此粘贴 .srt 字幕内容；完全留空则自动离线语音识别转写！"
          />
        </div>
      </template>

      <template v-else>
        <div class="upload-box">
          <label>
            <strong>选择电子书 / 文档（.epub / .txt / .md，最大 25MB）</strong>
            <input type="file" accept=".epub,.txt,.md,.markdown" @change="onPickEbook" />
          </label>
          <template v-if="chapters.length">
            <strong>已解析 {{ chapters.length }} 章，选择要导入的章节：</strong>
            <div class="chapter-list">
              <button
                v-for="ch in chapters"
                :key="ch.index"
                type="button"
                class="chapter-item"
                :class="{ selected: selectedChapter === ch.index }"
                @click="selectedChapter = ch.index"
              >
                <b>第 {{ ch.index }} 章 · {{ ch.title }}</b>
                <span>{{ ch.char_count.toLocaleString() }} 字符</span>
                <small>{{ ch.preview }}</small>
              </button>
            </div>
          </template>
        </div>
      </template>
      <details v-if="preview.length">
        <summary>分句预览 · 约 {{ preview.length }} 句 · {{ Math.ceil(preview.length / 40) }} 组</summary>
        <ol>
          <li v-for="(line, index) in preview.slice(0, 40)" :key="index">{{ line }}</li>
        </ol>
        <small v-if="preview.length > 40">仅预览前 40 句，建课时保留全部内容。</small>
      </details>
      <button v-if="mode === 'text'" type="button" class="primary" @click="submitTextPack">
        {{ busy ? '正在建课...' : '一键生成互动精读与听写课包' }}
      </button>
      <button v-else-if="mode === 'audio'" type="button" class="primary" @click="submitAudioPack">
        {{ busy ? '正在离线转写与建课...' : '一键生成音频三阶精听课包' }}
      </button>
      <button v-else type="button" class="primary" :disabled="!chapters.length" @click="submitEbookChapter">
        {{ busy ? '正在导入章节并建课...' : '导入所选章节生成互动课包' }}
      </button>
      </fieldset>
      <progress v-if="busy" aria-label="正在生成课包" />
      <p v-if="statusMsg" class="ok-msg">{{ statusMsg }}</p>
      <p v-if="errorMsg" class="err-msg">{{ errorMsg }}</p>
    </section>
  </div>
</template>

<style scoped>
.creator-page { display: flex; flex-direction: column; gap: 16px; }
fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
audio, progress { display: block; width: 100%; margin-top: 8px; }
details { margin: 12px 0; }
summary { cursor: pointer; font-weight: 600; }
ol { max-height: 250px; overflow: auto; line-height: 1.7; overflow-wrap: anywhere; }
small { display: block; margin-bottom: 10px; color: var(--muted); }
h2 { margin-top: 0; }
.sub { color: var(--muted); font-size: 13.5px; margin-top: -4px; }
.tab-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0; }
.form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-bottom: 12px; }
.form-grid label { display: flex; flex-direction: column; gap: 4px; font-size: 13.5px; font-weight: 600; }
.form-grid input, .form-grid select, .text-area {
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.text-area { width: 100%; margin-bottom: 12px; resize: vertical; }
.upload-box {
  background: var(--surface-subtle);
  border: 1px dashed var(--muted);
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 12px;
}
.upload-box label { display: flex; flex-direction: column; gap: 6px; font-size: 13.5px; }
.ok-msg { color: var(--success); font-weight: 600; margin-top: 10px; }
.err-msg { color: var(--danger); font-weight: 600; margin-top: 10px; }
.chapter-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 320px;
  overflow: auto;
}
.chapter-item {
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 8px 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
  cursor: pointer;
  font: inherit;
  color: inherit;
}
.chapter-item small {
  color: var(--muted);
  font-size: 12px;
  margin: 0;
  display: block;
}
.chapter-item.selected {
  border-color: var(--primary);
  background: var(--primary-soft);
}
</style>
