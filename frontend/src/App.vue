<script setup lang="ts">
/**
 * 应用主壳组件：现代可折叠左侧边栏 + 吸顶上下文返回栏 + 悬浮回顶/返回 + 三套主题 + URL Hash 状态保持。
 */
import { computed, defineAsyncComponent, onMounted, onUnmounted, ref, watch } from 'vue'
import {
  ApiError,
  api,
  getAutoSpeak,
  getPreferredAccent,
  getTheme,
  getTtsEngine,
  setAutoSpeak,
  setPreferredAccent,
  setTheme,
  setTtsEngine,
  type ThemeMode,
} from './api/client'
import type { LearningPathResponse, ModuleId, Profile } from './types/models'
import AppSidebar, { type ActiveView } from './components/AppSidebar.vue'
import FloatingNavActions from './components/FloatingNavActions.vue'
import GlobalSearchModal from './components/GlobalSearchModal.vue'
import ProfileSettingsModal from './components/ProfileSettingsModal.vue'
import HomeView from './views/HomeView.vue'

// 路由级按需懒加载：将写作(Harper WASM/真题JSON)、句法、复习、词书、教材、看板拆分为独立分包，首屏 JS 体积直降 50%+
const LessonView = defineAsyncComponent(() => import('./views/LessonView.vue'))
const LibraryView = defineAsyncComponent(() => import('./views/LibraryView.vue'))
const ReviewView = defineAsyncComponent(() => import('./views/ReviewView.vue'))
const StatsView = defineAsyncComponent(() => import('./views/StatsView.vue'))
const SyntaxView = defineAsyncComponent(() => import('./views/SyntaxView.vue'))
const WordbooksView = defineAsyncComponent(() => import('./views/WordbooksView.vue'))
const WritingView = defineAsyncComponent(() => import('./views/WritingView.vue'))

const MODULE_LABELS: Record<ModuleId | 'all', string> = {
  all: '学习路径总览',
  phonetics: '1. 音标拼读',
  vocabulary: '2. 单词训练',
  grammar: '3. 语法专题',
  reading: '4. 阅读理解',
  listening: '5. 听力精听',
  speaking: '6. 口语跟读',
}

const VIEW_LABELS: Record<ActiveView, string> = {
  home: '学习路径总览',
  lesson: '课程学习',
  review: 'FSRS 复习中心',
  writing: '写作与语法纠错',
  syntax: '英语长难句精析',
  creator: '我的教材',
  stats: '学习看板',
  wordbooks: '我的词书',
}

const needsPasscode = ref(false)
const passcodeInput = ref('')
const authError = ref('')

const profiles = ref<Profile[]>([])
const activeProfileId = ref('')
const learningPath = ref<LearningPathResponse | null>(null)
const dueCount = ref(0)

const activeView = ref<ActiveView>('home')
const selectedModule = ref<ModuleId | 'all'>('all')
const activeLessonId = ref('')
const initialWordbookId = ref('')
const retryItemId = ref('')
const initialMode = ref('')
const fromLibrary = ref(false)
const syntaxInitialText = ref('')
const syntaxSourceTitle = ref('')
const offlineReady = ref({ tts: false, asr: false, ecdict: false })

const sidebarCollapsed = ref(
  typeof localStorage !== 'undefined' && localStorage.getItem('english_study_sidebar') === '1',
)
const focusMode = ref(false)
const showSearchModal = ref(false)
const showSettingsModal = ref(false)
const pendingProfile = ref<Profile | null>(null)
const pinPromptInput = ref('')
const pinPromptError = ref('')

const currentAccent = computed(() => getPreferredAccent())
const autoSpeak = computed(() => getAutoSpeak())
const ttsEngine = computed(() => getTtsEngine())
const themeMode = computed(() => getTheme())

const activeProfile = computed(
  () => profiles.value.find((p) => p.id === activeProfileId.value) ?? null,
)

const canGoBack = computed(
  () => activeView.value !== 'home' || selectedModule.value !== 'all',
)

const backButtonLabel = computed(() => {
  if (activeView.value === 'lesson') return fromLibrary.value ? '← 返回我的教材' : '← 返回课程列表'
  if (activeView.value === 'syntax' && syntaxSourceTitle.value) return '← 返回原课程'
  return '← 返回上一页'
})

const currentTitle = computed(() => {
  if (activeView.value === 'home') return MODULE_LABELS[selectedModule.value]
  if (activeView.value === 'lesson') return '正在学习'
  return VIEW_LABELS[activeView.value]
})

function toggleSidebar(): void {
  sidebarCollapsed.value = !sidebarCollapsed.value
  try {
    localStorage.setItem('english_study_sidebar', sidebarCollapsed.value ? '1' : '0')
  } catch { /* ignore */ }
}

function toggleAccent(): void {
  setPreferredAccent(getPreferredAccent() === 'us' ? 'uk' : 'us')
}

function toggleAutoSpeak(): void {
  setAutoSpeak(!getAutoSpeak())
}

function toggleTtsEngine(): void {
  setTtsEngine(getTtsEngine() === 'auto' ? 'fast' : 'auto')
}

function windowTop(): void {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function cycleTheme(): void {
  const order: ThemeMode[] = ['light', 'sepia', 'dark']
  const next = order[(order.indexOf(getTheme()) + 1) % order.length]
  setTheme(next)
}

function themeLabel(mode: ThemeMode): string {
  if (mode === 'sepia') return '📜 护眼'
  if (mode === 'dark') return '🌙 暗黑'
  return '☀️ 亮白'
}

// ── URL Hash 状态同步（刷新不丢当前课程/页面，支持浏览器前进后退） ──
let syncingFromHash = false

function buildHash(): string {
  if (activeView.value === 'lesson' && activeLessonId.value) {
    return `#/lesson/${encodeURIComponent(activeLessonId.value)}`
  }
  if (activeView.value === 'home') {
    return selectedModule.value === 'all' ? '#/home' : `#/module/${selectedModule.value}`
  }
  return `#/${activeView.value}`
}

function applyHash(): void {
  const raw = (window.location.hash || '').replace(/^#\/?/, '')
  if (!raw || raw === 'home') {
    activeView.value = 'home'
    selectedModule.value = 'all'
    return
  }
  const [head, arg] = raw.split('/')
  if (head === 'module' && arg && Object.hasOwn(MODULE_LABELS, arg)) {
    activeView.value = 'home'
    selectedModule.value = arg as ModuleId
    return
  }
  if (head === 'lesson' && arg) {
    activeLessonId.value = decodeURIComponent(arg)
    activeView.value = 'lesson'
    return
  }
  const validViews: ActiveView[] = ['review', 'writing', 'syntax', 'creator', 'stats', 'wordbooks']
  if (validViews.includes(head as ActiveView)) {
    activeView.value = head as ActiveView
  }
}

watch([activeView, selectedModule, activeLessonId], () => {
  if (syncingFromHash) return
  const target = buildHash()
  if (window.location.hash !== target) {
    window.history.pushState(null, '', target)
  }
})

function onHashChange(): void {
  syncingFromHash = true
  applyHash()
  syncingFromHash = false
}

function goBack(): void {
  if (activeView.value === 'lesson') {
    if (fromLibrary.value) {
      activeView.value = 'creator'
    } else {
      returnHome()
    }
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  if (activeView.value === 'syntax' && syntaxSourceTitle.value && activeLessonId.value) {
    initialMode.value = ''
    activeView.value = 'lesson'
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  if (activeView.value !== 'home') {
    returnHome()
    window.scrollTo({ top: 0, behavior: 'smooth' })
    return
  }
  if (selectedModule.value !== 'all') {
    selectedModule.value = 'all'
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
}

let pathRequest = 0
async function refreshProfileData(): Promise<void> {
  if (!activeProfileId.value) return
  const request = ++pathRequest
  const id = activeProfileId.value
  const pathData = await api.getLearningPath(id)
  if (id !== activeProfileId.value || request !== pathRequest) return
  learningPath.value = pathData
  dueCount.value = pathData.due_count
}

async function bootstrap(): Promise<void> {
  authError.value = ''
  try {
    const health = await api.getHealth()
    offlineReady.value = {
      tts: Boolean(health.offline_tts_ready),
      asr: Boolean(health.offline_asr_ready),
      ecdict: Boolean(health.ecdict_ready),
    }
    const list = await api.listProfiles()
    profiles.value = list
    needsPasscode.value = false
    if (!activeProfileId.value && list.length > 0) {
      const savedPid = typeof localStorage !== 'undefined' ? localStorage.getItem('english_study_profile') : ''
      activeProfileId.value = list.some((p) => p.id === savedPid) ? savedPid! : list[0].id
    }
    await refreshProfileData()
    if (health.lan_mode && !health.passcode_required) {
      authError.value = '提示：局域网模式建议设置家庭访问口令（ENGLISH_STUDY_PASSCODE）。'
    }
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      needsPasscode.value = true
      return
    }
    authError.value = err instanceof Error ? err.message : '初始化失败'
  }
}

async function submitPasscode(): Promise<void> {
  authError.value = ''
  try {
    await api.loginPasscode(passcodeInput.value)
    passcodeInput.value = ''
    await bootstrap()
  } catch (err) {
    authError.value = err instanceof Error ? err.message : '口令验证失败'
  }
}

async function switchProfile(nextId: string): Promise<void> {
  if (nextId === activeProfileId.value) return
  const target = profiles.value.find((p) => p.id === nextId)
  if (target?.has_pin) {
    pendingProfile.value = target
    pinPromptInput.value = ''
    pinPromptError.value = ''
    return
  }
  activeProfileId.value = nextId
  try { localStorage.setItem('english_study_profile', nextId) } catch { /* ignore */ }
  activeView.value = 'home'
  selectedModule.value = 'all'
  await refreshProfileData()
}

async function confirmSwitchWithPin(): Promise<void> {
  if (!pendingProfile.value) return
  pinPromptError.value = ''
  try {
    await api.verifyProfilePin(pendingProfile.value.id, pinPromptInput.value)
    activeProfileId.value = pendingProfile.value.id
    try { localStorage.setItem('english_study_profile', pendingProfile.value.id) } catch { /* ignore */ }
    pendingProfile.value = null
    pinPromptInput.value = ''
    activeView.value = 'home'
    selectedModule.value = 'all'
    await refreshProfileData()
  } catch (err) {
    pinPromptError.value = err instanceof Error ? err.message : 'PIN 码验证失败'
  }
}

function returnHome(): void {
  activeView.value = 'home'
  refreshProfileData().catch(() => { authError.value = '刷新学习数据失败，请重新加载页面。' })
}

function selectModuleTab(mod: ModuleId | 'all'): void {
  selectedModule.value = mod
  returnHome()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function navigateView(view: ActiveView): void {
  if (view === 'syntax') syntaxSourceTitle.value = ''
  if (view === 'wordbooks') initialWordbookId.value = ''
  activeView.value = view
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function openLesson(lessonId: string, itemId = '', mode = ''): void {
  fromLibrary.value = activeView.value === 'creator'
  initialMode.value = mode
  retryItemId.value = itemId
  activeLessonId.value = lessonId
  activeView.value = 'lesson'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function openSyntaxFromLesson(text: string, sourceTitle: string): void {
  syntaxInitialText.value = text
  syntaxSourceTitle.value = sourceTitle
  activeView.value = 'syntax'
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function refreshVisiblePlan(): void {
  if (!document.hidden && activeView.value === 'home' && activeProfileId.value) returnHome()
}

function onGlobalShortcut(ev: KeyboardEvent): void {
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'k') {
    ev.preventDefault()
    showSearchModal.value = !showSearchModal.value
  } else if (ev.altKey && ev.key === 'ArrowLeft' && canGoBack.value) {
    ev.preventDefault()
    goBack()
  }
}

onMounted(() => {
  syncingFromHash = true
  applyHash()
  syncingFromHash = false
  void bootstrap()
  window.addEventListener('hashchange', onHashChange)
  window.addEventListener('keydown', onGlobalShortcut)
  document.addEventListener('visibilitychange', refreshVisiblePlan)
})
onUnmounted(() => {
  window.removeEventListener('hashchange', onHashChange)
  window.removeEventListener('keydown', onGlobalShortcut)
  document.removeEventListener('visibilitychange', refreshVisiblePlan)
})
</script>

<template>
  <div class="app-layout" :class="{ focus: focusMode }">
    <AppSidebar
      v-if="!needsPasscode && activeProfileId && !focusMode"
      :active-view="activeView"
      :selected-module="selectedModule"
      :due-count="dueCount"
      :collapsed="sidebarCollapsed"
      @select-module="selectModuleTab"
      @navigate="navigateView"
      @toggle-collapse="toggleSidebar"
      @open-search="showSearchModal = true"
    />

    <div class="main-col">
      <!-- 吸顶上下文导航与全局设置顶栏：长页面任意位置都可一键返回上一页 -->
      <header class="sticky-topbar">
        <div class="tb-left">
          <button
            v-if="!needsPasscode && activeProfileId && canGoBack"
            type="button"
            class="back-pill"
            title="返回上一页 (Alt+←)"
            @click="goBack"
          >
            {{ backButtonLabel }}
          </button>
          <span class="page-title">{{ currentTitle }}</span>
          <button class="inline-top" type="button" title="回到页面顶部" @click="windowTop">↑ 顶部</button>
          <span v-if="offlineReady.tts && offlineReady.asr" class="status-dot" title="纯离线语音、词典与评测引擎已就绪">
            ● 离线就绪
          </span>
        </div>

        <div v-if="!needsPasscode && profiles.length > 0" class="tb-right">
          <select
            class="profile-select"
            aria-label="切换学习档案"
            :value="activeProfileId"
            @change="switchProfile(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="p in profiles" :key="p.id" :value="p.id">
              {{ p.has_pin ? '🔒 ' : '' }}{{ p.name }}
            </option>
          </select>

          <button type="button" class="tool-btn" title="切换美式/英式离线发音" @click="toggleAccent">
            🔊 {{ currentAccent === 'us' ? 'US' : 'UK' }}
          </button>
          <button
            type="button"
            class="tool-btn"
            :class="{ mutedBtn: !autoSpeak }"
            title="开启或关闭点词、背词、词书与复习时的自动发音"
            @click="toggleAutoSpeak"
          >
            {{ autoSpeak ? '🔈 自动' : '🔇 手动' }}
          </button>
          <button
            type="button"
            class="tool-btn"
            title="切换离线语音模式：广播音质(Kokoro 优先) / 极速响应(Piper 0.15s 秒出)"
            @click="toggleTtsEngine"
          >
            {{ ttsEngine === 'fast' ? '⚡ 极速音' : '🎵 广播音' }}
          </button>
          <button
            type="button"
            class="tool-btn"
            title="切换界面主题（晴空亮白 / 护眼暖纸 / 深夜专注）"
            @click="cycleTheme"
          >
            {{ themeLabel(themeMode) }}
          </button>
          <button
            type="button"
            class="tool-btn"
            :class="{ primary: focusMode }"
            title="开启或退出专注模式（隐藏侧边栏）"
            @click="focusMode = !focusMode"
          >
            {{ focusMode ? '退出专注' : '🧘 专注' }}
          </button>
          <button
            v-if="activeProfile"
            type="button"
            class="tool-btn"
            title="家长锁、新建档案与一键备份"
            @click="showSettingsModal = true"
          >
            ⚙️ 设置
          </button>
        </div>
      </header>

      <main class="container">
        <div v-if="authError" class="notice">{{ authError }}</div>

        <section v-if="needsPasscode" class="card login-card">
          <h2>家庭局域网访问验证</h2>
          <p>请输入管理员设置的家庭访问口令以进入学习档案。</p>
          <div class="login-row">
            <input
              v-model="passcodeInput"
              type="password"
              placeholder="输入家庭访问口令"
              @keyup.enter="submitPasscode"
            />
            <button type="button" class="primary" @click="submitPasscode">解锁进入</button>
          </div>
        </section>

        <template v-else-if="activeProfileId">
          <HomeView
            :key="activeProfileId"
            v-if="activeView === 'home'"
            :learning-path="learningPath?.profile_id === activeProfileId ? learningPath : null"
            :selected-module="selectedModule"
            :due-count="dueCount"
            @select-module="(m) => (selectedModule = m)"
            @open-lesson="openLesson"
            @wordbooks="(id) => { initialWordbookId = id || ''; activeView = 'wordbooks' }"
            @open-textbook="(id) => openLesson(id)"
            @open-review="activeView = 'review'"
          />
          <LessonView
            v-else-if="activeView === 'lesson'"
            :profile-id="activeProfileId"
            :lesson-id="activeLessonId"
            :retry-item-id="retryItemId"
            :key="activeProfileId + ':' + activeLessonId"
            :initial-mode="initialMode"
            @back="goBack"
            @updated="dueCount++"
            @analyze-sentence="openSyntaxFromLesson"
          />
          <SyntaxView
            v-else-if="activeView === 'syntax' && activeProfile"
            :key="activeProfileId"
            :profile-id="activeProfileId"
            :allowed-stages="activeProfile.allowed_stages"
            :initial-text="syntaxInitialText"
            :source-title="syntaxSourceTitle"
            @back="goBack"
            @updated="refreshProfileData"
          />
          <WritingView
            :profile-id="activeProfileId"
            :key="activeProfileId"
            v-else-if="activeView === 'writing' && activeProfile"
            :allowed-stages="activeProfile.allowed_stages"
          />
          <WordbooksView
            v-else-if="activeView === 'wordbooks'"
            :key="activeProfileId"
            :profile-id="activeProfileId"
            :initial-book-id="initialWordbookId"
            @updated="refreshProfileData"
          />
          <LibraryView
            v-else-if="activeView === 'creator' && activeProfile"
            :key="activeProfileId"
            :profile-id="activeProfileId"
            :allowed-stages="activeProfile.allowed_stages"
            @open="(id, mode) => openLesson(id, '', mode)"
          />
          <StatsView
            @retry="openLesson"
            v-else-if="activeView === 'stats'"
            :profile-id="activeProfileId"
            @open-review="activeView = 'review'"
          />
          <ReviewView
            v-else
            :profile-id="activeProfileId"
            @updated="refreshProfileData"
            @retry="openLesson"
          />
        </template>
      </main>
    </div>

    <FloatingNavActions
      v-if="!needsPasscode && activeProfileId"
      :can-go-back="canGoBack"
      :back-label="backButtonLabel"
      @back="goBack"
    />

    <GlobalSearchModal
      v-if="showSearchModal && activeProfileId"
      :profile-id="activeProfileId"
      @close="showSearchModal = false"
      @navigate="navigateView"
      @select-module="selectModuleTab"
      @updated="refreshProfileData"
    />

    <!-- 家长锁 PIN 码解锁弹窗 -->
    <div v-if="pendingProfile" class="pin-mask" @click.self="pendingProfile = null">
      <div class="card pin-dialog">
        <h3>🔒 请输入「{{ pendingProfile.name }}」PIN 码</h3>
        <div class="login-row">
          <input
            v-model="pinPromptInput"
            type="password"
            placeholder="输入 PIN 码解锁切换"
            @keyup.enter="confirmSwitchWithPin"
          />
          <button type="button" class="primary" @click="confirmSwitchWithPin">解锁</button>
          <button type="button" @click="pendingProfile = null">取消</button>
        </div>
        <div v-if="pinPromptError" class="pin-err">{{ pinPromptError }}</div>
      </div>
    </div>

    <ProfileSettingsModal
      v-if="showSettingsModal && activeProfile"
      :active-profile="activeProfile"
      @close="showSettingsModal = false"
      @updated="bootstrap"
    />
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  overflow-wrap: anywhere;
}
.main-col {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.sticky-topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  background: var(--topbar-bg);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  padding: 10px 20px;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.tb-left,
.tb-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}
.back-pill {
  padding: 6px 12px;
  font-size: 13.5px;
  font-weight: 700;
  background: var(--primary-soft);
  color: var(--primary-ink);
  border-color: transparent;
}
.back-pill:hover {
  background: var(--action);
  color:var(--on-action);
}
.page-title {
  font-weight: 700;
  font-size: 15px;
  color: var(--text);
}
.inline-top { display: none; }
@media (max-width: 1440px) {
  .inline-top {
    display: inline-flex;
    padding: 6px 10px;
    font-size: 13px;
    color: var(--primary-ink);
  }
}
.status-dot {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--success);
  background: var(--success-soft);
  padding: 2px 8px;
  border-radius: 999px;
}
.profile-select {
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
  font-size: 13px;
  max-width: 195px;
}
.tool-btn {
  padding: 6px 10px;
  font-size: 12.5px;
  white-space: nowrap;
}
.mutedBtn {
  color: var(--muted);
  background: var(--surface-subtle);
}
.container {
  width: 100%;
  max-width: 1080px;
  margin: 0 auto;
  padding: 20px 24px 64px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.app-layout.focus .container {
  max-width: 920px;
}
.login-card {
  max-width: 460px;
  margin: 40px auto;
}
.login-row {
  display: flex;
  gap: 8px;
}
.login-row input {
  flex: 1;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.pin-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  z-index: 60;
}
.pin-dialog {
  width: 100%;
  max-width: 420px;
}
.pin-dialog h3 {
  margin-top: 0;
}
.pin-err {
  margin-top: 8px;
  color: var(--danger);
  font-size: 13px;
}
@media (max-width: 880px) {
  .sticky-topbar {
    padding: 8px 12px;
  }
  .status-dot {
    display: none;
  }
  .container {
    padding: 12px 12px 84px;
  }
}
</style>
