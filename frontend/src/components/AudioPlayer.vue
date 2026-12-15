<script setup lang="ts">
/**
 * 离线音频单句重播与变速播放组件。
 */
import { ref, watch } from 'vue'

const props = defineProps<{
  src: string
  label?: string
}>()

const audioRef = ref<HTMLAudioElement | null>(null)
const rate = ref(1)
const loopEnabled = ref(false)
const errorText = ref('')

watch(
  () => props.src,
  () => {
    errorText.value = ''
  },
)

function replay(): void {
  const el = audioRef.value
  if (!el) return
  errorText.value = ''
  el.currentTime = 0
  el.playbackRate = rate.value
  el.play().catch(() => {
    errorText.value = '音频播放失败，请确认离线音频已生成或点击浏览器播放按钮。'
  })
}

function setRate(nextRate: number): void {
  rate.value = nextRate
  if (audioRef.value) {
    audioRef.value.playbackRate = nextRate
  }
}
</script>

<template>
  <div class="audio-box">
    <div class="audio-controls">
      <button type="button" class="primary" @click="replay">
        ▶ {{ label || '单句重播' }}
      </button>
      <div class="rate-group">
        <button
          v-for="r in [0.75, 1, 1.2, 1.5]"
          :key="r"
          type="button"
          :class="{ active: rate === r }"
          @click="setRate(r)"
        >
          {{ r }}x
        </button>
        <button
          type="button"
          :class="{ active: loopEnabled }"
          title="开启或关闭单句无限循环"
          @click="loopEnabled = !loopEnabled"
        >
          🔁 {{ loopEnabled ? '循环中' : '单句循环' }}
        </button>
      </div>
    </div>
    <audio ref="audioRef" :src="src" :loop="loopEnabled" controls preload="none" class="native-audio" />
    <div v-if="errorText" class="err-text">{{ errorText }}</div>
  </div>
</template>

<style scoped>
.audio-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.audio-controls {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.rate-group {
  flex-wrap: wrap;
  display: flex;
  gap: 4px;
}
.rate-group button.active {
  background: var(--primary-soft);
  border-color: var(--primary);
  color: var(--primary-ink);
}
.native-audio {
  width: 100%;
  max-width: 440px;
  height: 36px;
}
.err-text {
  color: var(--danger);
  font-size: 13px;
}
</style>
