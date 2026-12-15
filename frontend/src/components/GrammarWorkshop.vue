<script setup lang="ts">
/**
 * 四六级 / 雅思托福系统语法与长难句专题交互台。
 * 包含三大交互模块：五大基本简单句型解剖、4×4 英语 16 种时态交互矩阵、长难句“一键剥皮找主干”拆解器。
 * 严格遵循学段隔离：小学档案仅展示小学基础语法导览，不暴露四六级/雅思托福高阶内容。
 */
import { computed, ref } from 'vue'
import { buildTtsUrl } from '../api/client'
import {
  ASPECT_COLS,
  CHUNK_LEGEND,
  LONG_SENTENCE_CASES,
  SIMPLE_PATTERNS,
  TENSE_MATRIX,
  TIME_ROWS,
  type TenseCell,
} from '../data/grammarWorkshopData'

const props = defineProps<{
  allowedStages: string[]
}>()

const isPrimaryOnly = computed(() =>
  props.allowedStages.every((s) => s === 'kids' || s === 'primary'),
)

const activeTab = ref<'simple' | 'tense' | 'long'>('long')
const selectedTenseId = ref('present-perfect')
const selectedCaseId = ref(LONG_SENTENCE_CASES[0].id)
const stripStep = ref<0 | 1 | 2 | 3>(1)
let audioPlayer: HTMLAudioElement | null = null

const activeTense = computed<TenseCell>(
  () => TENSE_MATRIX.find((t) => t.id === selectedTenseId.value) ?? TENSE_MATRIX[0],
)

const activeCase = computed(
  () => LONG_SENTENCE_CASES.find((c) => c.id === selectedCaseId.value) ?? LONG_SENTENCE_CASES[0],
)

function getTenseCell(time: TenseCell['time'], aspect: TenseCell['aspect']): TenseCell | undefined {
  return TENSE_MATRIX.find((t) => t.time === time && t.aspect === aspect)
}

function speakText(text: string): void {
  if (!text) return
  if (audioPlayer) audioPlayer.pause()
  audioPlayer = new Audio(buildTtsUrl(text))
  audioPlayer.play().catch(() => {
    // 忽略浏览器自动播放策略限制
  })
}
</script>

<template>
  <section v-if="isPrimaryOnly" class="card workshop-card">
    <h3>小学核心语法路线导览</h3>
    <p class="sub">
      按顺序攻克：Be 动词与代词 → 一般现在时 → 名词单复数与冠词 → 现在进行时 → 一般过去时 → 一般将来时与时间介词。
      点击下方对应单元即可边学规则边做随堂小测。
    </p>
  </section>

  <section v-else class="card workshop-card">
    <div class="workshop-head">
      <div>
        <span class="tag-pill">四六级 / 雅思 / 托福专题交互实验室</span>
        <h3>简单句 · 16 种时态矩阵 · 长难句剥皮找主干</h3>
        <p class="sub">
          融合旋元佑《语法俱乐部》(llwslc/grammar-club) 与逻辑语法 (mahavivo/logical-grammar) 体系：先立五大简单句骨架，再用 4×4 矩阵打通全部时态，最后用四步剥离法读懂 40 词学术长难句。
        </p>
      </div>
      <div class="tab-bar">
        <button type="button" :class="{ primary: activeTab === 'simple' }" @click="activeTab = 'simple'">
          一、五大简单句型
        </button>
        <button type="button" :class="{ primary: activeTab === 'tense' }" @click="activeTab = 'tense'">
          二、16 种时态矩阵
        </button>
        <button type="button" :class="{ primary: activeTab === 'long' }" @click="activeTab = 'long'">
          三、长难句剥皮拆解
        </button>
      </div>
    </div>

    <!-- Tab 1: 五大简单句型 -->
    <div v-if="activeTab === 'simple'" class="panel-stack">
      <div class="legend-row">
        <span v-for="lg in CHUNK_LEGEND" :key="lg.role" class="legend-chip" :class="`role-${lg.role}`">
          {{ lg.label }}
        </span>
      </div>
      <div v-for="pat in SIMPLE_PATTERNS" :key="pat.code" class="pattern-card">
        <div class="pat-head">
          <span class="code-badge">{{ pat.code }}</span>
          <strong>{{ pat.name }}</strong>
          <code class="formula-pill">{{ pat.formula }}</code>
          <button
            type="button"
            class="mini-play"
            @click="speakText(pat.chunks.map((c) => c.text).join(' '))"
          >
            ▶ 朗读例句
          </button>
        </div>
        <div class="chunk-sentence">
          <span
            v-for="(ch, idx) in pat.chunks"
            :key="idx"
            class="chunk-token"
            :class="`role-${ch.role}`"
            :title="ch.label"
          >
            {{ ch.text }}
            <small class="chunk-tag">{{ ch.label }}</small>
          </span>
        </div>
        <div class="cn-line">{{ pat.translation }}</div>
        <div class="tip-line">考场心法：{{ pat.tip }}</div>
      </div>
    </div>

    <!-- Tab 2: 16 种时态 4×4 交互矩阵 -->
    <div v-else-if="activeTab === 'tense'" class="panel-stack">
      <p class="sub">
        点击任意单元格查看公式、考场标志词与真题例句（带 ★ 为四六级 / 雅思 / 托福核心必考时态）：
      </p>
      <div class="matrix-scroll">
        <table class="tense-table">
          <thead>
            <tr>
              <th>时间 \ 状态</th>
              <th v-for="col in ASPECT_COLS" :key="col.id">{{ col.label }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in TIME_ROWS" :key="row.id">
              <th>{{ row.label }}</th>
              <td v-for="col in ASPECT_COLS" :key="col.id">
                <button
                  v-if="getTenseCell(row.id, col.id)"
                  type="button"
                  class="matrix-btn"
                  :class="{
                    selected: selectedTenseId === getTenseCell(row.id, col.id)!.id,
                    core: getTenseCell(row.id, col.id)!.examCore,
                  }"
                  @click="selectedTenseId = getTenseCell(row.id, col.id)!.id"
                >
                  <span class="t-name">
                    {{ getTenseCell(row.id, col.id)!.examCore ? '★ ' : '' }}{{ getTenseCell(row.id, col.id)!.name }}
                  </span>
                  <span class="t-form">{{ getTenseCell(row.id, col.id)!.formula }}</span>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="tense-detail">
        <div class="detail-top">
          <div>
            <strong>{{ activeTense.name }}（{{ activeTense.enName }}）</strong>
            <code class="formula-pill">{{ activeTense.formula }}</code>
          </div>
          <button type="button" class="mini-play" @click="speakText(activeTense.example)">
            ▶ 朗读真题例句
          </button>
        </div>
        <div><strong>核心视角：</strong>{{ activeTense.meaning }}</div>
        <div><strong>高频标志词：</strong>{{ activeTense.signals }}</div>
        <div class="ex-box">
          <div class="en-line">{{ activeTense.example }}</div>
          <div class="cn-line">{{ activeTense.translation }}</div>
        </div>
        <div class="pitfall-line">考场避坑：{{ activeTense.pitfall }}</div>
      </div>
    </div>

    <!-- Tab 3: 长难句剥皮找主干 -->
    <div v-else class="panel-stack">
      <div class="case-tabs">
        <button
          v-for="item in LONG_SENTENCE_CASES"
          :key="item.id"
          type="button"
          :class="{ primary: activeCase.id === item.id }"
          @click="selectedCaseId = item.id"
        >
          {{ item.title.split('：')[0] }}
        </button>
      </div>

      <div class="case-box">
        <div class="detail-top">
          <div>
            <span class="badge">{{ activeCase.tag }}</span>
            <strong class="case-title">{{ activeCase.title }}</strong>
          </div>
          <button type="button" class="mini-play" @click="speakText(activeCase.fullText)">
            ▶ 朗读原句
          </button>
        </div>

        <div class="step-controls">
          <button type="button" :class="{ primary: stripStep === 0 }" @click="stripStep = 0">
            0. 看原始长句
          </button>
          <button type="button" :class="{ primary: stripStep === 1 }" @click="stripStep = 1">
            1. 标出主干与修饰语
          </button>
          <button type="button" :class="{ primary: stripStep === 2 }" @click="stripStep = 2">
            2. 剥离修饰只看主干
          </button>
          <button type="button" :class="{ primary: stripStep === 3 }" @click="stripStep = 3">
            3. 查看全步拆解与精译
          </button>
        </div>

        <div v-if="stripStep === 0" class="raw-sentence">{{ activeCase.fullText }}</div>

        <div v-else class="chunk-sentence">
          <span
            v-for="(ch, idx) in activeCase.chunks"
            :key="idx"
            class="chunk-token"
            :class="[`role-${ch.role}`, { dimmed: stripStep >= 2 && ch.role === 'modifier' }]"
          >
            {{ ch.text }}
            <small class="chunk-tag">{{ ch.label }}</small>
          </span>
        </div>

        <div v-if="stripStep >= 2" class="skeleton-box">
          <strong>压缩后核心主干：</strong>{{ activeCase.skeleton }}
        </div>

        <div v-if="stripStep === 3" class="steps-box">
          <div class="cn-line"><strong>精准译文：</strong>{{ activeCase.translation }}</div>
          <ol class="step-list">
            <li v-for="(s, i) in activeCase.steps" :key="i">{{ s }}</li>
          </ol>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.workshop-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  border-top: 4px solid var(--primary);
}
.workshop-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
}
.workshop-head h3 {
  margin: 6px 0 4px;
}
.tag-pill {
  display: inline-block;
  background: var(--primary-soft);
  color: var(--primary-ink);
  font-size: 12px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 999px;
}
.sub {
  margin: 0;
  color: var(--muted);
  font-size: 13.5px;
}
.tab-bar,
.case-tabs,
.step-controls,
.legend-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.panel-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.pattern-card,
.tense-detail,
.case-box {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.pat-head,
.detail-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.code-badge {
  background: var(--action);
  color:var(--on-action);
  padding: 2px 8px;
  border-radius: 6px;
  font-weight: 700;
  font-size: 12px;
}
.formula-pill {
  background: var(--primary-soft);
  color: var(--primary-ink);
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12.5px;
}
.mini-play {
  padding: 4px 10px;
  font-size: 12px;
  background: var(--primary-soft);
  border-color: transparent;
  color: var(--primary-ink);
}
.chunk-sentence {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  line-height: 1.8;
}
.chunk-token {
  display: inline-flex;
  flex-direction: column;
  padding: 4px 8px;
  border-radius: 8px;
  font-weight: 600;
  transition: opacity 0.2s ease, transform 0.2s ease;
}
.chunk-token.dimmed {
  opacity: 0.28;
  text-decoration: line-through;
}
.chunk-tag {
  font-size: 11px;
  font-weight: 500;
  opacity: 0.85;
}
.legend-chip {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 6px;
  font-weight: 600;
}
.role-subject { background: var(--primary-soft); color: var(--primary-ink); }
.role-verb { background: var(--danger-soft); color: var(--danger); }
.role-object { background: var(--success-soft); color: var(--success); }
.role-clause { background: var(--violet-soft); color: var(--violet); }
.role-modifier { background: var(--surface-subtle); color: var(--text-secondary); border: 1px dashed var(--muted); }
.matrix-scroll {
  overflow-x: auto;
}
.tense-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 640px;
}
.tense-table th,
.tense-table td {
  border: 1px solid var(--border);
  padding: 6px;
  text-align: left;
  vertical-align: top;
}
.tense-table th {
  background: var(--surface-subtle);
  font-size: 12.5px;
}
.matrix-btn {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 6px 8px;
  background: var(--surface);
  border: 1px solid transparent;
  text-align: left;
}
.matrix-btn.core {
  background: var(--primary-soft);
}
.matrix-btn.selected {
  border-color: var(--primary);
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.2);
}
.t-name {
  font-weight: 700;
  font-size: 13px;
}
.t-form {
  font-size: 11.5px;
  color: var(--muted);
}
.ex-box {
  background: var(--surface);
  border-left: 3px solid var(--primary);
  padding: 8px 10px;
  border-radius: 6px;
}
.en-line { font-weight: 600; }
.cn-line { font-size: 13.5px; color: var(--text-secondary); }
.tip-line,
.pitfall-line {
  font-size: 13px;
  color: var(--warning);
  background: var(--warning-soft);
  border: 1px solid var(--warning);
  padding: 6px 10px;
  border-radius: 6px;
}
.raw-sentence {
  font-size: 16px;
  line-height: 1.7;
  padding: 10px 12px;
  background: var(--surface);
  border-radius: 8px;
  border: 1px solid var(--border);
}
.skeleton-box {
  background: var(--success-soft);
  border: 1px solid var(--success);
  color: var(--success);
  padding: 8px 12px;
  border-radius: 8px;
}
.case-title {
  margin-left: 8px;
}
.step-list {
  margin: 6px 0 0;
  padding-left: 20px;
  font-size: 13.5px;
  color: var(--text-secondary);
  display: flex;
  flex-direction: column;
  gap: 4px;
}
</style>
