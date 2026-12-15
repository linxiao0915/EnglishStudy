<script setup lang="ts">
/**
 * 离线英语写作与语法纠错工坊视图。
 * 集成开源 Harper WebAssembly 引擎，根据当前档案学段自动匹配小学日记或四六级/雅思托福作文题目。
 */
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api/client'
import type { AIStatus } from '../types/models'
import WritingHistoryPanel from '../components/WritingHistoryPanel.vue'
import {
  EXAM_PROMPTS,
  PRIMARY_PROMPTS,
  applySuggestionToText,
  runOfflineGrammarCheck,
  type WritingIssue,
  type WritingPromptPreset,
  type WritingSuggestion,
} from '../utils/harperLinter'

const props = defineProps<{
  profileId: string
  allowedStages: string[]
}>()

const isPrimaryOnly = computed(() =>
  props.allowedStages.every((s) => s === 'kids' || s === 'primary'),
)

const prompts = computed<WritingPromptPreset[]>(() =>
  isPrimaryOnly.value ? PRIMARY_PROMPTS : EXAM_PROMPTS,
)

const selectedPromptId = ref('')
const dialect = ref<'us' | 'uk'>('us')
const essayText = ref('')
const issues = ref<WritingIssue[]>([])
const checking = ref(false)
const hasChecked = ref(false)
const engineError = ref('')

const aiStatus = ref<AIStatus>({ available: false, models: [], default_model: '' })
const selectedAiModel = ref('')
const aiLoading = ref(false)
const aiFeedback = ref('')

onMounted(async () => {
  try {
    const st = await api.getAiStatus()
    aiStatus.value = st
    selectedAiModel.value = st.default_model
  } catch {
    // 本机未运行 Ollama 时静默忽略
  }
})

async function runOllamaCoach(): Promise<void> {
  if (!essayText.value.trim()) return
  const revision = editRevision
  aiLoading.value = true
  engineError.value = ''
  try {
    const res = await api.coachWriting({
      essay: essayText.value,
      stage_label: activePrompt.value?.stageLabel || '四六级 / 雅思托福',
      model: selectedAiModel.value || undefined,
    })
    if (revision !== editRevision) return
    aiFeedback.value = `【本地模型 ${res.model} 练习反馈，仅供参考】\n${res.feedback}`
  } catch (err) {
    if (revision === editRevision) engineError.value = err instanceof Error ? err.message : '调用本机 Ollama 失败'
  } finally {
    aiLoading.value = false
  }
}

const activePrompt = computed(
  () => prompts.value.find((p) => p.id === selectedPromptId.value) ?? prompts.value[0],
)

const wordCount = computed(() => {
  const tokens = essayText.value.trim().match(/[A-Za-z0-9'-]+/g)
  return tokens ? tokens.length : 0
})

const sentenceCount = computed(() => {
  const matches = essayText.value.trim().match(/[.!?]+/g)
  return matches ? matches.length : essayText.value.trim() ? 1 : 0
})

const targetPercent = computed(() => {
  const target = activePrompt.value?.targetWords || 100
  return Math.min(100, Math.round((wordCount.value / target) * 100))
})

watch(
  prompts,
  (list) => {
    if (list.length > 0 && !list.some((p) => p.id === selectedPromptId.value)) {
      selectedPromptId.value = list[0].id
    }
  },
  { immediate: true },
)

// 草稿与历史版本迁移至后端 SQLite（纳入停写备份，跨设备共享）。
type EssayVersion = { text: string; at: number }
const versions = ref<EssayVersion[]>([])
const compareIndex = ref(0)
const compared = computed(() => versions.value[compareIndex.value])
const saveMessage = ref('')
const historyError = ref('')
let editRevision = 0
let loadingDraft = false
let draftSaveTimer: ReturnType<typeof setTimeout> | null = null

function resetFeedback(): void {
  editRevision++
  issues.value = []
  hasChecked.value = false
  aiFeedback.value = ''
  engineError.value = ''
}

const promptId = computed(() => activePrompt.value?.id ?? '')

watch(
  () => [props.profileId, promptId.value],
  async ([pid, prompt]) => {
    if (!prompt || typeof pid !== 'string') return
    loadingDraft = true
    resetFeedback()
    compareIndex.value = 0
    versions.value = []
    essayText.value = ''
    saveMessage.value = ''
    historyError.value = ''
    const localKey = `english-study:writing:${encodeURIComponent(pid)}:${prompt}`
    try {
      const [draft, serverVersions] = await Promise.all([
        api.getWritingDraft(pid, prompt),
        api.listWritingVersions(pid, prompt),
      ])
      const localDraft = localStorage.getItem(localKey) ?? ''
      let localVersions: EssayVersion[] = []
      try {
        const parsed = JSON.parse(localStorage.getItem(localKey + ':versions') ?? '[]')
        if (Array.isArray(parsed)) {
          localVersions = parsed.filter((v) => typeof v?.text === 'string' && Number.isFinite(v?.at))
        }
      } catch {
        localVersions = []
      }

      // 一次性迁移旧浏览器草稿/版本到服务器（服务器为空时才写入，绝不覆盖已有记录）。
      let finalDraft = draft.essay_text
      if (!finalDraft && localDraft) {
        await api.saveWritingDraft({ profile_id: pid, prompt_id: prompt, essay_text: localDraft })
        finalDraft = localDraft
      }
      let finalVersions = serverVersions
      if (finalVersions.length === 0 && localVersions.length > 0) {
        for (const v of localVersions) {
          await api.saveWritingVersion({
            profile_id: pid,
            prompt_id: prompt,
            essay_text: v.text,
            word_count: 0,
            issue_count: 0,
            saved_at_ms: v.at,
          })
        }
        finalVersions = await api.listWritingVersions(pid, prompt)
      }

      essayText.value = finalDraft
      versions.value = finalVersions.map((v) => ({ text: v.text, at: v.at }))
      if (essayText.value) saveMessage.value = '已恢复服务器草稿'
      if (localDraft || localVersions.length) {
        localStorage.removeItem(localKey)
        localStorage.removeItem(localKey + ':versions')
      }
    } catch {
      historyError.value = '无法读取服务器写作记录，请检查后端服务。'
    } finally {
      loadingDraft = false
    }
  },
  { immediate: true },
)

watch(essayText, value => {
  if (loadingDraft) return
  resetFeedback()
  if (draftSaveTimer) clearTimeout(draftSaveTimer)
  draftSaveTimer = setTimeout(async () => {
    const prompt = promptId.value
    if (!prompt) return
    try {
      await api.saveWritingDraft({ profile_id: props.profileId, prompt_id: prompt, essay_text: value })
      saveMessage.value = '草稿已自动保存到服务器'
    } catch {
      saveMessage.value = '草稿保存失败，请先复制正文备份'
    }
  }, 600)
}, { flush: 'sync' })

async function saveVersion(): Promise<boolean> {
  if (!essayText.value.trim() || versions.value[0]?.text === essayText.value) return true
  if (historyError.value || !promptId.value) return false
  const at = Date.now()
  const updated = [{ text: essayText.value, at }, ...versions.value]
  try {
    await api.saveWritingVersion({
      profile_id: props.profileId,
      prompt_id: promptId.value,
      essay_text: essayText.value,
      word_count: wordCount.value,
      issue_count: issues.value.length,
      saved_at_ms: at,
    })
    versions.value = updated
    compareIndex.value = 0
    saveMessage.value = '已保存新版本'
    return true
  } catch {
    saveMessage.value = '版本保存失败，请检查后端服务'
    return false
  }
}

async function restoreVersion(): Promise<void> {
  const chosen = compared.value
  if (chosen && (await saveVersion())) essayText.value = chosen.text
}

async function checkGrammar(): Promise<void> {
  if (!essayText.value.trim()) {
    issues.value = []
    hasChecked.value = false
    return
  }
  await saveVersion()
  const revision = editRevision
  const variant = dialect.value
  checking.value = true
  engineError.value = ''
  try {
    const found = await runOfflineGrammarCheck(essayText.value, variant)
    if (revision !== editRevision || variant !== dialect.value) return
    issues.value = found
    hasChecked.value = true
  } catch (err) {
    if (revision === editRevision) engineError.value = err instanceof Error ? err.message : 'Harper 离线引擎初始化失败'
  } finally {
    checking.value = false
  }
}

async function applyFix(issue: WritingIssue, suggestion: WritingSuggestion): Promise<void> {
  essayText.value = applySuggestionToText(essayText.value, issue, suggestion)
  await checkGrammar()
}

async function loadSample(): Promise<void> {
  if (!activePrompt.value || !(await saveVersion())) return
  essayText.value = activePrompt.value.sampleWithErrors
  await checkGrammar()
}

async function clearEssay(): Promise<void> {
  if (!(await saveVersion())) return
  essayText.value = ''
  issues.value = []
  hasChecked.value = false
  engineError.value = ''
}
</script>

<template>
  <div class="writing-page">
    <section class="card">
      <div class="head-row">
        <div>
          <h2>英语写作与离线语法纠错</h2>
          <p class="sub">
            内置开源 <strong>Harper WebAssembly</strong> 离线语法引擎（Apache-2.0），100% 本地运行不上传隐私。
          </p>
        </div>
        <label class="dialect-box">
          英语变体：
          <select v-model="dialect" :disabled="checking" @change="hasChecked && checkGrammar()">
            <option value="us">美式英语（US / TOEFL）</option>
            <option value="uk">英式英语（UK / IELTS）</option>
          </select>
        </label>
      </div>

      <select v-if="prompts.length > 6" v-model="selectedPromptId" class="prompt-picker" aria-label="选择写作题目">
        <option v-for="p in prompts" :key="p.id" :value="p.id">{{ p.title }}</option>
      </select>
      <div class="prompt-tabs" :class="{ extensive: prompts.length > 6 }">
        <button
          v-for="p in prompts"
          :key="p.id"
          type="button"
          :class="{ primary: activePrompt?.id === p.id }"
          @click="selectedPromptId = p.id"
        >
          {{ p.title }}
        </button>
      </div>

      <div v-if="activePrompt" class="prompt-box">
        <span class="badge">{{ activePrompt.stageLabel }} · 建议 {{ activePrompt.targetWords }} 词</span>
        <p class="prompt-desc">{{ activePrompt.instruction }}</p>
      </div>

      <textarea
        v-model="essayText"
        rows="9"
        class="essay-input"
        placeholder="在此输入英文短文或作文，点击下方按钮立即离线检查拼写、主谓一致、冠词与常见语法问题..."
      />

      <div class="meter-row">
        <div class="counts">
          <span>词数：<strong>{{ wordCount }}</strong> / {{ activePrompt?.targetWords ?? 100 }}</span>
          <span>句数：<strong>{{ sentenceCount }}</strong></span>
        </div>
        <div class="bar-wrap">
          <div class="bar-fill" :style="{ width: `${targetPercent}%` }" />
        </div>
      </div>

      <div class="action-row">
        <button type="button" :disabled="!essayText.trim() || versions[0]?.text === essayText" @click="saveVersion">保存版本</button>
        <span class="sub" role="status">{{ saveMessage }}</span>
        <span v-if="historyError" class="err-msg">{{ historyError }}</span>
      </div>
      <details v-if="activePrompt?.modelEssay" class="prompt-box">
        <summary>📖 展开查看本真题高分参考范文（建议独立写完后再对照学习）</summary>
        <p style="margin-top: 8px; white-space: pre-wrap; line-height: 1.75;">{{ activePrompt.modelEssay }}</p>
      </details>

      <WritingHistoryPanel
        :versions="versions"
        :current-text="essayText"
        @restore="(v) => { compareIndex = versions.indexOf(v); restoreVersion() }"
      />

      <div class="action-row">
        <button type="button" class="primary" :disabled="checking || !essayText.trim()" @click="checkGrammar">
          {{ checking ? '正在离线分析...' : '开始语法与拼写纠错（Harper）' }}
        </button>
        <button
          v-if="aiStatus.available"
          type="button"
          class="ai-btn"
          :disabled="aiLoading || !essayText.trim()"
          @click="runOllamaCoach"
        >
          {{ aiLoading ? '本机大模型升格中...' : `🤖 本机 Ollama 深度润色 (${selectedAiModel})` }}
        </button>
        <button type="button" @click="loadSample">加载含错例句（体验纠错）</button>
        <button type="button" @click="clearEssay">清空内容</button>
      </div>

      <div v-if="aiFeedback" class="ai-box">{{ aiFeedback }}</div>
      <div v-else-if="!aiStatus.available" class="ai-tip">
        可选扩展：若在本机运行开源 <code>ollama run qwen2.5:7b</code>（127.0.0.1:11434，零外传），此处将自动解锁「本地 AI 作文评分与高分句型升格」。
      </div>

      <p v-if="engineError" class="err-msg">{{ engineError }}</p>
    </section>

    <section class="card">
      <h3>
        纠错结果
        <span v-if="hasChecked" class="badge">
          {{ issues.length === 0 ? '未发现明显问题' : `发现 ${issues.length} 处可优化` }}
        </span>
      </h3>

      <div v-if="!hasChecked" class="empty">
        写完一段英文后，点击「开始语法与拼写纠错」，或点击「加载含错例句」立即体验离线批改。
      </div>

      <div v-else-if="issues.length === 0" class="ok-box">
        太棒了！Harper 离线引擎未在当前文本中检测到拼写或基础语法错误。
      </div>

      <div v-else class="issue-list">
        <div v-for="issue in issues" :key="issue.id" class="issue-card">
          <div class="issue-head">
            <span class="kind-tag">{{ issue.kind }}</span>
            <code class="problem-word">{{ issue.problemText }}</code>
          </div>
          <p class="issue-msg">{{ issue.message }}</p>
          <div v-if="issue.suggestions.length > 0" class="fix-row">
            <button
              v-for="(sug, idx) in issue.suggestions.slice(0, 4)"
              :key="idx"
              type="button"
              class="fix-btn"
              @click="applyFix(issue, sug)"
            >
              一键{{ sug.label }}
            </button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.comparison { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(270px, 100%), 1fr)); gap: 16px; margin-top: 14px; }
.comparison p { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; }
summary { cursor: pointer; }
.writing-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
h2,
h3 {
  margin-top: 0;
}
.head-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
}
.sub {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 13.5px;
}
.dialect-box select {
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.prompt-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}
.prompt-picker { display: none; }
@media (max-width: 760px) {
  .prompt-tabs.extensive { display: none; }
  .prompt-picker {
    display: block;
    width: 100%;
    margin-top: 12px;
    padding: 10px;
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    font: inherit;
  }
}
.prompt-box {
  margin-top: 12px;
  padding: 10px 12px;
  background: var(--surface-subtle);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 8px;
}
.prompt-box summary {
  color: var(--primary-ink);
  font-weight: 600;
}
.prompt-desc {
  margin: 6px 0 0;
  font-size: 14px;
}
.essay-input {
  width: 100%;
  margin-top: 12px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid var(--border-strong);
  background: var(--bg);
  font: inherit;
  line-height: 1.6;
  resize: vertical;
}
.meter-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 8px;
  flex-wrap: wrap;
}
.counts {
  display: flex;
  gap: 14px;
  font-size: 13px;
  color: var(--muted);
}
.bar-wrap {
  flex: 1;
  min-width: 140px;
  height: 8px;
  background: var(--border-strong);
  border-radius: 999px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  background: var(--primary);
  transition: width 0.2s ease;
}
.action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}
.err-msg {
  color: var(--danger);
  margin-top: 8px;
}
.empty {
  color: var(--muted);
}
.ok-box {
  background: var(--success-soft);
  border: 1px solid var(--success);
  color: var(--success);
  padding: 12px;
  border-radius: 8px;
  font-weight: 600;
}
.issue-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.issue-card {
  border: 1px solid var(--border);
  border-left: 4px solid var(--warning);
  border-radius: 8px;
  padding: 10px 12px;
  background: var(--surface);
}
.issue-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.kind-tag {
  background: var(--warning-soft);
  color: var(--warning);
  font-size: 12px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
}
.problem-word {
  background: var(--danger-soft);
  color: var(--danger);
  padding: 2px 8px;
  border-radius: 6px;
  font-weight: 700;
}
.issue-msg {
  margin: 6px 0;
  font-size: 14px;
}
.fix-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.fix-btn {
  padding: 4px 10px;
  font-size: 12.5px;
  background: var(--primary-soft);
  border-color: var(--primary);
  color: var(--primary-ink);
}
.ai-btn {
  background: var(--accent-fill);
  border-color: var(--accent-fill);
  color:var(--on-action);
}
.ai-box {
  margin-top: 12px;
  white-space: pre-wrap;
  background: var(--cyan-soft);
  border: 1px solid var(--cyan);
  color: var(--cyan);
  padding: 12px;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.65;
}
.ai-tip {
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--muted);
}
</style>
