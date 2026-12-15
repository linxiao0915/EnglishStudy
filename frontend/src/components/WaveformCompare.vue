<script setup lang="ts">
/**
 * 双轨包络波形节奏可视化与 AB 自动连播对比组件（对标 Enjoy App / SpeechShadowing）。
 * 纯浏览器原生 Web Audio API 实现，零重型第三方音频库依赖。
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  referenceSrc: string
  userSrc: string
}>()

const refBars = ref<number[]>([])
const userBars = ref<number[]>([])
const abPlaying = ref(false)
let activeAudio: HTMLAudioElement | null = null

async function computePeaks(url: string, barCount = 44): Promise<number[]> {
  if (!url || typeof AudioContext === 'undefined') return []
  const ctx = new AudioContext()
  try {
    const res = await fetch(url, { credentials: 'include' })
    if (!res.ok) return []
    const buf = await res.arrayBuffer()
    const audioBuf = await ctx.decodeAudioData(buf)
    const data = audioBuf.getChannelData(0)
    const step = Math.max(1, Math.floor(data.length / barCount))
    const peaks: number[] = []
    for (let i = 0; i < barCount; i++) {
      let max = 0
      const start = i * step
      for (let j = 0; j < step && start + j < data.length; j++) {
        const abs = Math.abs(data[start + j])
        if (abs > max) max = abs
      }
      peaks.push(max)
    }
    const peakMax = Math.max(...peaks, 0.02)
    return peaks.map((p) => Math.max(10, Math.round((p / peakMax) * 100)))
  } catch {
    return []
  } finally {
    await ctx.close()
  }
}

async function refreshWaveforms(): Promise<void> {
  const [r, u] = await Promise.all([
    computePeaks(props.referenceSrc),
    computePeaks(props.userSrc),
  ])
  refBars.value = r
  userBars.value = u
}

function playSingle(url: string): Promise<void> {
  return new Promise((resolve) => {
    const audio = new Audio(url)
    activeAudio = audio
    audio.onended = () => resolve()
    audio.onerror = () => resolve()
    audio.play().catch(() => resolve())
  })
}

async function playAbCompare(): Promise<void> {
  if (abPlaying.value) {
    activeAudio?.pause()
    abPlaying.value = false
    return
  }
  abPlaying.value = true
  try {
    if (props.referenceSrc) await playSingle(props.referenceSrc)
    if (abPlaying.value && props.userSrc) await playSingle(props.userSrc)
  } finally {
    abPlaying.value = false
  }
}

onMounted(refreshWaveforms)
onBeforeUnmount(() => {
  abPlaying.value = false
  activeAudio?.pause()
  activeAudio = null
})
watch(() => [props.referenceSrc, props.userSrc], refreshWaveforms)
</script>

<template>
  <div class="wave-compare">
    <div class="wave-header">
      <strong>原声 vs 我的跟读 · 节奏包络对比</strong>
      <button type="button" class="primary mini-ab" @click="playAbCompare">
        {{ abPlaying ? '⏹ 停止连播' : '▶ 一键 AB 连播（先原声 → 后我的录音）' }}
      </button>
    </div>

    <div class="track-row">
      <span class="track-label">标准原声</span>
      <div class="bars">
        <span
          v-for="(h, idx) in refBars"
          :key="idx"
          class="bar ref-bar"
          :style="{ height: `${h}%` }"
        />
      </div>
    </div>

    <div class="track-row">
      <span class="track-label">我的录音</span>
      <div class="bars">
        <span
          v-for="(h, idx) in userBars"
          :key="idx"
          class="bar user-bar"
          :style="{ height: `${h}%` }"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.wave-compare {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.wave-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13px;
}
.mini-ab {
  padding: 4px 10px;
  font-size: 12.5px;
}
.track-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.track-label {
  width: 60px;
  font-size: 12px;
  color: var(--muted);
}
.bars {
  flex: 1;
  height: 32px;
  display: flex;
  align-items: center;
  gap: 2px;
  background: var(--surface-subtle);
  padding: 3px 6px;
  border-radius: 6px;
}
.bar {
  flex: 1;
  border-radius: 2px;
  min-height: 3px;
}
.ref-bar {
  background: #3b82f6;
}
.user-bar {
  background: #10b981;
}
</style>
