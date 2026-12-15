<script setup lang="ts">
/**
 * 英语长难句词法与句法结构精析模块视图（对标 spaCy 依存分析 + 77 万词 ECDICT + 本机 Ollama）。
 * 支持：段落自动分句、彩色成分高亮、一键剥离修饰提取主干、交互句法结构树、从句拆解、逐词词法表、
 * 生词加入 FSRS 复习队列或「我的词书」，以及个人长难句收藏库。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { api, buildTtsUrl } from '../api/client'
import { syntaxApi, type SavedSentenceItem, type SyntaxSentence, type SyntaxToken } from '../api/syntax'
import { wordbooks, type BookSummary } from '../api/wordbooks'
import type { AIStatus } from '../types/models'
import SyntaxTreeNode from '../components/SyntaxTreeNode.vue'

const props = defineProps<{
  profileId: string
  allowedStages: string[]
  initialText?: string
  sourceTitle?: string
}>()

const emit = defineEmits<{
  back: []
  updated: []
}>()

const isPrimaryOnly = computed(() =>
  props.allowedStages.every((s) => s === 'kids' || s === 'primary'),
)

const SAMPLE_TEXTS = computed(() =>
  isPrimaryOnly.value
    ? [
        {
          label: '小学定语与状语例句',
          text: 'The friendly teacher in our school reads interesting stories every morning.',
        },
        {
          label: '小学时间从句例句',
          text: 'When spring comes, children fly colorful kites happily in the green park.',
        },
      ]
    : [
        {
          label: '定语从句经典句',
          text: 'The young man who is reading a book in the library is my brother.',
        },
        {
          label: '六级/雅思多层长难句',
          text: 'While digital dictionaries offer instant definitions, studies conducted across multiple universities demonstrate that learners who infer meaning from context retain vocabulary far longer.',
        },
        {
          label: '托福同位语+被动长句',
          text: 'The widespread assumption that early bilingualism confuses young children has been thoroughly overturned by neuroimaging evidence gathered over three decades.',
        },
      ],
)

const inputText = ref(props.initialText || '')
const analyzing = ref(false)
const errorMsg = ref('')
const toastMsg = ref('')
const sentences = ref<SyntaxSentence[]>([])
const activeIdx = ref(0)
const stripModifiers = ref(false)

const savedList = ref<SavedSentenceItem[]>([])
const userBooks = ref<BookSummary[]>([])
const targetBookId = ref('')
const aiStatus = ref<AIStatus>({ available: false, models: [], default_model: '' })
const aiExplainMap = ref<Record<number, string>>({})
const aiLoading = ref(false)
let audioEl: HTMLAudioElement | null = null

const currentSent = computed<SyntaxSentence | null>(() => sentences.value[activeIdx.value] ?? null)

const REMOVABLE_ROLES = new Set(['rel_clause', 'adv_clause', 'nonfinite', 'prep_phrase', 'modifier'])

function speak(text: string): void {
  if (!text) return
  if (audioEl) audioEl.pause()
  audioEl = new Audio(buildTtsUrl(text))
  audioEl.play().catch(() => {})
}

function showToast(msg: string): void {
  toastMsg.value = msg
  setTimeout(() => {
    if (toastMsg.value === msg) toastMsg.value = ''
  }, 3200)
}

async function runAnalyze(customText?: string): Promise<void> {
  if (typeof customText === 'string') inputText.value = customText
  if (!inputText.value.trim()) {
    errorMsg.value = '请先输入或选择一段英文句子。'
    return
  }
  analyzing.value = true
  errorMsg.value = ''
  try {
    const res = await syntaxApi.analyze(inputText.value)
    sentences.value = res.sentences
    activeIdx.value = 0
    stripModifiers.value = false
    aiExplainMap.value = {}
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : '句法精析失败'
  } finally {
    analyzing.value = false
  }
}

async function refreshAuxiliary(): Promise<void> {
  if (!props.profileId) return
  const [saved, books] = await Promise.all([
    syntaxApi.listSaved(props.profileId).catch(() => []),
    wordbooks.list(props.profileId).catch(() => []),
  ])
  savedList.value = saved
  userBooks.value = books.filter((b) => !b.trashed)
  if (userBooks.value.length > 0 && !userBooks.value.some((b) => b.id === targetBookId.value)) {
    targetBookId.value = userBooks.value[0].id
  }
}

async function saveCurrentSentence(): Promise<void> {
  if (!currentSent.value) return
  await syntaxApi.saveSentence({
    profile_id: props.profileId,
    sentence_text: currentSent.value.text,
    pattern_name: currentSent.value.pattern_name,
    skeleton_text: currentSent.value.layers.core_skeleton,
    source_title: props.sourceTitle || '句子精析工坊',
  })
  showToast('★ 已收藏到个人长难句库！')
  await refreshAuxiliary()
}

async function removeSavedSentence(id: number): Promise<void> {
  await syntaxApi.deleteSaved(id, props.profileId)
  await refreshAuxiliary()
}

async function collectToFsrs(tok: SyntaxToken): Promise<void> {
  if (!currentSent.value) return
  const res = await api.collectVocab({
    profile_id: props.profileId,
    word: tok.lemma || tok.word,
    phonetic: tok.phonetic,
    meaning: tok.meaning || `${tok.pos_cn}（句法精析收集）`,
    lesson_id: 'syntax-analyzer',
    item_id: `sent-${currentSent.value.order}`,
    source_sentence: currentSent.value.text,
  })
  showToast(res.created ? `已加入 FSRS 复习队列：${tok.lemma || tok.word}` : `已在生词本中，已补充本句语境`)
  emit('updated')
}

async function addToWordbook(tok: SyntaxToken): Promise<void> {
  if (!targetBookId.value || !currentSent.value) return
  const detail = await wordbooks.get(props.profileId, targetBookId.value)
  const word = tok.lemma || tok.word
  if (detail.words.some((w) => w.word.toLowerCase() === word.toLowerCase())) {
    showToast(`「${word}」已在词书《${detail.title}》中`)
    return
  }
  await wordbooks.save(props.profileId, detail.id, {
    title: detail.title,
    category: detail.category,
    cover: detail.cover,
    unit_size: detail.unit_size,
    daily_goal: detail.daily_goal,
    revision: detail.revision,
    words: [
      ...detail.words.map((w) => ({
        word: w.word,
        phonetic: w.phonetic,
        meaning: w.meaning,
        example: w.example,
      })),
      {
        word,
        phonetic: tok.phonetic,
        meaning: tok.meaning || tok.pos_cn,
        example: currentSent.value.text,
      },
    ],
  })
  showToast(`已将「${word}」加入我的词书《${detail.title}》！`)
}

async function askAiExplain(): Promise<void> {
  if (!currentSent.value) return
  aiLoading.value = true
  errorMsg.value = ''
  try {
    const res = await syntaxApi.aiExplain({
      sentence: currentSent.value.text,
      skeleton: currentSent.value.layers.core_skeleton,
      pattern: currentSent.value.pattern_name,
      stage_label: isPrimaryOnly.value ? '小学英语' : '四六级 / 雅思托福',
      model: aiStatus.value.default_model || undefined,
    })
    aiExplainMap.value = { ...aiExplainMap.value, [currentSent.value.order]: res.explanation }
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : '调用本机 Ollama 失败'
  } finally {
    aiLoading.value = false
  }
}

onMounted(async () => {
  await refreshAuxiliary()
  api.getAiStatus().then((st) => (aiStatus.value = st)).catch(() => {})
  if (props.initialText?.trim()) {
    await runAnalyze(props.initialText)
  } else if (SAMPLE_TEXTS.value.length > 0) {
    await runAnalyze(SAMPLE_TEXTS.value[0].text)
  }
})

watch(() => props.profileId, refreshAuxiliary)
watch(
  () => props.initialText,
  (val) => {
    if (val?.trim()) void runAnalyze(val)
  },
)
</script>

<template>
  <div class="syntax-page">
    <!-- 输入与示例栏 -->
    <section class="card">
      <div class="top-head">
        <div>
          <h2>🔍 英语长难句词法与句法结构精析</h2>
          <p class="sub">
            内置本地开源 <strong>spaCy 依存句法引擎 + 77 万词 ECDICT</strong>，100% 离线完成分句、彩色成分标注、三阶主干提取、句法树与词法解析。
          </p>
        </div>
        <button v-if="sourceTitle" type="button" @click="emit('back')">
          ← 返回「{{ sourceTitle }}」
        </button>
      </div>

      <div class="sample-bar">
        <span class="muted-label">快速体验示例：</span>
        <button
          v-for="sp in SAMPLE_TEXTS"
          :key="sp.label"
          type="button"
          @click="runAnalyze(sp.text)"
        >
          {{ sp.label }}
        </button>
      </div>

      <textarea
        v-model="inputText"
        rows="4"
        class="input-area"
        placeholder="在此粘贴任意英文长难句或整段文章（自动按句切分，逐句拆解主谓宾与从句）..."
      />

      <div class="action-bar">
        <button type="button" class="primary" :disabled="analyzing" @click="runAnalyze()">
          {{ analyzing ? '正在离线拆解句法...' : '🔍 开始词法与句法精析' }}
        </button>
        <button type="button" @click="inputText = ''; sentences = []">清空</button>
        <span v-if="toastMsg" class="ok-msg">{{ toastMsg }}</span>
        <span v-if="errorMsg" class="err-msg">{{ errorMsg }}</span>
      </div>
    </section>

    <!-- 逐句精析结果 -->
    <template v-if="currentSent">
      <div v-if="sentences.length > 1" class="sent-tabs">
        <button
          v-for="(s, idx) in sentences"
          :key="s.order"
          type="button"
          :class="{ primary: activeIdx === idx }"
          @click="activeIdx = idx"
        >
          第 {{ s.order }} 句（{{ s.word_count }} 词 · {{ s.pattern_code }}）
        </button>
      </div>

      <!-- 1. 彩色句子成分与分层主干提取 -->
      <section class="card">
        <div class="top-head">
          <div class="meta-pills">
            <span class="pattern-badge">基本句型：{{ currentSent.pattern_name }}</span>
            <span class="badge">{{ currentSent.word_count }} 词</span>
          </div>
          <div class="btn-group">
            <button type="button" @click="speak(currentSent.text)">🔊 朗读整句</button>
            <button type="button" @click="stripModifiers = !stripModifiers">
              {{ stripModifiers ? '恢复全部修饰成分' : '✂️ 淡化从句与修饰（只看主干）' }}
            </button>
            <button type="button" class="primary" @click="saveCurrentSentence">★ 收藏长难句</button>
            <button
              v-if="aiStatus.available"
              type="button"
              class="ai-btn"
              :disabled="aiLoading"
              @click="askAiExplain"
            >
              {{ aiLoading ? 'AI 解析中...' : '🤖 本机 AI 直译/意译与仿写' }}
            </button>
          </div>
        </div>

        <div class="legend-bar">
          <span class="lg role-subject">🔵 主语</span>
          <span class="lg role-verb">🔴 谓语/系动词</span>
          <span class="lg role-object">🟢 宾语/表语/补语</span>
          <span class="lg role-rel_clause">🟣 定语从句</span>
          <span class="lg role-noun_clause">🟠 名词性从句</span>
          <span class="lg role-adv_clause">🩵 状语从句</span>
          <span class="lg role-nonfinite">🟤 非谓语/介词修饰</span>
        </div>

        <div class="colored-chunks">
          <button
            v-for="(ch, idx) in currentSent.chunks"
            :key="idx"
            type="button"
            class="chunk-card"
            :class="[`role-${ch.role}`, { dimmed: stripModifiers && REMOVABLE_ROLES.has(ch.role) }]"
            title="点击单独朗读该成分短语"
            @click="speak(ch.text)"
          >
            <span class="ch-txt">{{ ch.text }}</span>
            <small class="ch-lbl">{{ ch.label }}</small>
          </button>
        </div>

        <!-- 三阶主干提取 -->
        <div class="layers-box">
          <div><strong>① 完整原句：</strong>{{ currentSent.layers.original }}</div>
          <div><strong>② 剥离修饰后：</strong>{{ currentSent.layers.stripped_modifiers }}</div>
          <div class="core-line">
            <strong>③ 最小核心主干：</strong>{{ currentSent.layers.core_skeleton }}
            <button type="button" class="mini-btn" @click="speak(currentSent.layers.core_skeleton)">🔊 读主干</button>
          </div>
        </div>

        <div v-if="aiExplainMap[currentSent.order]" class="ai-box">
          {{ aiExplainMap[currentSent.order] }}
        </div>
      </section>

      <!-- 2. 可视化句法结构树 & 从句/语法要点并排 -->
      <div class="two-col">
        <section class="card">
          <h3>🌳 交互式句法结构树（点击 🔊 可分层跟读）</h3>
          <SyntaxTreeNode :node="currentSent.tree" @speak="speak" />
        </section>

        <section class="card">
          <h3>📌 从句拆解与语法知识点</h3>
          <div v-if="currentSent.clauses.length > 0" class="clause-list">
            <div v-for="(cl, idx) in currentSent.clauses" :key="idx" class="clause-item">
              <div class="cl-head">
                <span class="badge">{{ cl.kind }}</span>
                <code>引导词/核心：{{ cl.connector }}</code>
              </div>
              <div class="cl-text">{{ cl.text }}</div>
              <div class="cl-exp">{{ cl.explanation }}</div>
            </div>
          </div>
          <ul class="point-list">
            <li v-for="(pt, idx) in currentSent.grammar_points" :key="idx">{{ pt }}</li>
          </ul>
        </section>
      </div>

      <!-- 3. 逐词词法分析表 -->
      <section class="card">
        <div class="top-head">
          <h3>📖 逐词词法与句中成分详表</h3>
          <label v-if="userBooks.length > 0" class="book-pick">
            目标词书：
            <select v-model="targetBookId">
              <option v-for="b in userBooks" :key="b.id" :value="b.id">{{ b.title }}</option>
            </select>
          </label>
        </div>

        <div class="table-wrap">
          <table class="lex-table">
            <thead>
              <tr>
                <th>单词 (原形)</th>
                <th>音标</th>
                <th>词性 / 词形</th>
                <th>句中语法成分</th>
                <th>中文释义 & 考纲星级</th>
                <th>朗读与收集</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(tok, idx) in currentSent.tokens" :key="idx">
                <td>
                  <strong>{{ tok.word }}</strong>
                  <small v-if="tok.lemma !== tok.word.toLowerCase()" class="lemma"> ({{ tok.lemma }})</small>
                </td>
                <td class="mono">{{ tok.phonetic || '—' }}</td>
                <td>{{ tok.pos_cn }} · <small>{{ tok.morph_cn }}</small></td>
                <td><span class="role-tag">{{ tok.role_cn }}</span></td>
                <td>
                  {{ tok.meaning || '—' }}
                  <span v-if="tok.collins > 0" class="star"> {{ '★'.repeat(tok.collins) }}</span>
                  <span v-if="tok.exam_tag" class="exam-pill">{{ tok.exam_tag }}</span>
                </td>
                <td class="op-cell">
                  <button type="button" class="mini-btn" @click="speak(tok.word)">▶</button>
                  <button
                    v-if="tok.collectible"
                    type="button"
                    class="mini-btn"
                    @click="collectToFsrs(tok)"
                  >
                    +复习
                  </button>
                  <button
                    v-if="tok.collectible && targetBookId"
                    type="button"
                    class="mini-btn"
                    @click="addToWordbook(tok)"
                  >
                    +词书
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <!-- 4. 个人长难句收藏库 -->
    <section class="card">
      <h3>★ 我的长难句收藏库（共 {{ savedList.length }} 句）</h3>
      <p v-if="savedList.length === 0" class="sub">
        在阅读模块、我的教材或上方精析结果中点击「★ 收藏长难句」，即可在此沉淀专属高分句库。
      </p>
      <div v-else class="saved-list">
        <div v-for="item in savedList" :key="item.id" class="saved-row">
          <div class="saved-main">
            <div class="saved-meta">
              <span v-if="item.pattern_name" class="badge">{{ item.pattern_name }}</span>
              <span v-if="item.source_title" class="muted-label">来源：{{ item.source_title }}</span>
            </div>
            <div class="saved-sent">{{ item.sentence_text }}</div>
            <div v-if="item.skeleton_text" class="saved-skel">主干：{{ item.skeleton_text }}</div>
          </div>
          <div class="btn-group">
            <button type="button" @click="runAnalyze(item.sentence_text)">重新精析</button>
            <button type="button" @click="speak(item.sentence_text)">🔊</button>
            <button type="button" class="danger" @click="removeSavedSentence(item.id)">删除</button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.syntax-page { display: flex; flex-direction: column; gap: 16px; }
h2, h3 { margin: 0 0 8px; }
.sub, .muted-label { color: var(--muted); font-size: 13.5px; margin: 0; }
.top-head, .sample-bar, .action-bar, .sent-tabs, .btn-group, .meta-pills, .legend-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
}
.top-head { justify-content: space-between; margin-bottom: 10px; }
.sample-bar { margin-bottom: 10px; }
.input-area {
  width: 100%; padding: 10px 12px; border-radius: 10px; border: 1px solid var(--border);
  font: inherit; line-height: 1.6; resize: vertical; margin-bottom: 10px;
}
.pattern-badge { background: var(--action); color:var(--on-action); font-weight: 700; font-size: 13px; padding: 4px 12px; border-radius: 999px; }
.legend-bar { margin-bottom: 10px; }
.lg { font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 6px; }
.colored-chunks { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
.chunk-card {
  display: inline-flex; flex-direction: column; align-items: flex-start; text-align: left;
  padding: 6px 10px; border-radius: 8px; border: 1px solid transparent; cursor: pointer;
  transition: opacity 0.2s ease;
}
.chunk-card.dimmed { opacity: 0.25; text-decoration: line-through; }
.ch-txt { font-size: 16px; font-weight: 700; }
.ch-lbl { font-size: 11.5px; opacity: 0.85; }
.role-subject { background: var(--primary-soft); color: var(--primary-ink); }
.role-verb { background: var(--danger-soft); color: var(--danger); }
.role-object, .role-predicative { background: var(--success-soft); color: var(--success); }
.role-rel_clause { background: var(--violet-soft); color: var(--violet); }
.role-noun_clause { background: var(--orange-soft); color: var(--orange); }
.role-adv_clause { background: var(--cyan-soft); color: var(--cyan); }
.role-nonfinite, .role-prep_phrase, .role-modifier { background: var(--surface-subtle); color: var(--text-secondary); border-color: var(--border-strong); }
.layers-box {
  background: var(--surface-subtle); border: 1px solid var(--border); border-radius: 10px;
  padding: 10px 14px; display: flex; flex-direction: column; gap: 6px; font-size: 14.5px;
}
.core-line { color: var(--success); background: var(--success-soft); padding: 6px 10px; border-radius: 6px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 16px; }
.clause-list { display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; }
.clause-item { background: var(--surface-subtle); border-left: 3px solid var(--primary); padding: 8px 10px; border-radius: 6px; }
.cl-head { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.cl-text { font-weight: 600; margin: 4px 0 2px; }
.cl-exp { font-size: 13px; color: var(--muted); }
.point-list { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 6px; font-size: 14px; }
.table-wrap { overflow-x: auto; }
.lex-table { width: 100%; border-collapse: collapse; font-size: 13.5px; min-width: 680px; }
.lex-table th, .lex-table td { border-bottom: 1px solid var(--border); padding: 8px; text-align: left; }
.lex-table th { background: var(--surface-subtle); font-weight: 700; }
.lemma { color: var(--muted); }
.mono { font-family: ui-monospace, monospace; color: var(--text-secondary); }
.role-tag { background: var(--primary-soft); color: var(--primary-ink); font-weight: 600; padding: 2px 6px; border-radius: 4px; font-size: 12.5px; }
.star { color: var(--warning); font-size: 12px; }
.exam-pill { margin-left: 6px; background: var(--surface-subtle); padding: 1px 6px; border-radius: 4px; font-size: 11.5px; }
.op-cell { display: flex; gap: 4px; flex-wrap: wrap; }
.mini-btn { padding: 3px 8px; font-size: 12px; min-height: 28px; }
.book-pick select { padding: 4px 8px; border-radius: 6px; border: 1px solid var(--border); font: inherit; }
.ai-btn { background: var(--accent-fill); border-color: var(--accent-fill); color:var(--on-action); }
.ai-box { margin-top: 10px; white-space: pre-wrap; background: var(--cyan-soft); border: 1px solid var(--cyan); color: var(--cyan); padding: 12px; border-radius: 8px; font-size: 14px; line-height: 1.65; }
.saved-list { display: flex; flex-direction: column; gap: 10px; margin-top: 8px; }
.saved-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; padding: 10px 12px; background: var(--surface-subtle); border-radius: 8px; border: 1px solid var(--border); }
.saved-main { flex: 1; min-width: 240px; }
.saved-meta { display: flex; gap: 8px; align-items: center; margin-bottom: 4px; }
.saved-sent { font-weight: 600; }
.saved-skel { font-size: 13px; color: var(--success); margin-top: 2px; }
.ok-msg { color: var(--success); font-weight: 600; }
.err-msg { color: var(--danger); font-weight: 600; }
</style>
