<script setup lang="ts">
/**
 * 家长锁 PIN 码与档案管理面板组件。
 * 支持为当前档案设置/修改/清除 4~12 位家长锁 PIN 码，防止小朋友误切入高学段成人档案；
 * 同时支持快速创建新的家庭成员学习档案。
 */
import { onMounted, ref } from 'vue'
import { api, buildBackupDownloadUrl } from '../api/client'
import type { Profile } from '../types/models'

const props = defineProps<{
  activeProfile: Profile
}>()

const emit = defineEmits<{
  close: []
  updated: []
}>()

const currentPin = ref('')
const newPin = ref('')
const pinMsg = ref('')
const pinErr = ref('')

const newId = ref('')
const newName = ref('')
const newStage = ref<'primary' | 'junior' | 'senior' | 'cet4' | 'ielts'>('primary')
const createMsg = ref('')
const createErr = ref('')

const cacheStats = ref<{ file_count: number; total_mb: number; max_mb: number } | null>(null)
const cacheMsg = ref('')
const clearingCache = ref(false)

async function loadCacheStats(): Promise<void> {
  try {
    cacheStats.value = await api.getCacheStats()
  } catch {
    cacheStats.value = null
  }
}

async function handleClearCache(): Promise<void> {
  clearingCache.value = true
  cacheMsg.value = ''
  try {
    const res = await api.clearCache()
    cacheMsg.value = `已清理 ${res.deleted_files} 个语音缓存文件，释放 ${(res.freed_bytes / (1024 * 1024)).toFixed(2)} MB。`
    await loadCacheStats()
  } catch (err) {
    cacheMsg.value = err instanceof Error ? err.message : '清理失败'
  } finally {
    clearingCache.value = false
  }
}

onMounted(loadCacheStats)

async function savePin(clearMode = false): Promise<void> {
  pinMsg.value = ''
  pinErr.value = ''
  try {
    await api.updateProfilePin(props.activeProfile.id, currentPin.value, clearMode ? '' : newPin.value)
    currentPin.value = ''
    newPin.value = ''
    pinMsg.value = clearMode ? '已清除当前档案的家长锁 PIN 码。' : '已保存当前档案的家长锁 PIN 码！'
    emit('updated')
  } catch (err) {
    pinErr.value = err instanceof Error ? err.message : '操作失败'
  }
}

async function handleCreateProfile(): Promise<void> {
  createMsg.value = ''
  createErr.value = ''
  const id = newId.value.trim()
  const name = newName.value.trim()
  if (!id || !name) {
    createErr.value = '请同时填写「档案英文 ID」和「显示名称」（如 test3 / 小宝三年级）。'
    return
  }
  if (!/^[a-zA-Z0-9_-]{2,40}$/.test(id)) {
    createErr.value = '档案 ID 仅支持 2~40 位英文字母、数字、下划线或短横线。'
    return
  }
  const stagesMap: Record<string, string[]> = {
    primary: ['kids', 'primary'],
    junior: ['junior'],
    senior: ['senior'],
    cet4: ['cet4', 'cet6'],
    ielts: ['cet4', 'cet6', 'ielts', 'toefl'],
  }
  try {
    await api.createProfile({
      id,
      name,
      stage: newStage.value,
      allowed_stages: stagesMap[newStage.value],
    })
    newId.value = ''
    newName.value = ''
    createMsg.value = '新学习档案创建成功！'
    emit('updated')
  } catch (err) {
    createErr.value = err instanceof Error ? err.message : '创建失败'
  }
}
</script>

<template>
  <div class="modal-mask" @click.self="emit('close')">
    <div class="card modal-box">
      <div class="modal-head">
        <h3>🔒 家长锁与档案设置</h3>
        <button type="button" @click="emit('close')">关闭</button>
      </div>

      <section class="section">
        <h4>当前档案「{{ activeProfile.name }}」家长锁</h4>
        <p class="hint">
          当前状态：<strong>{{ activeProfile.has_pin ? '已启用 PIN 码锁定' : '未锁定' }}</strong>。
          为成人备考档案设置 4 位数字 PIN 码后，孩子从下拉框切换进来需先输 PIN 码。
        </p>
        <div class="form-col">
          <input
            v-if="activeProfile.has_pin"
            v-model="currentPin"
            type="password"
            placeholder="输入当前 PIN 码"
          />
          <input
            v-model="newPin"
            type="password"
            placeholder="输入新的 4~12 位 PIN 码（例如 1234）"
          />
          <div class="btn-row">
            <button type="button" class="primary" @click="savePin(false)">保存 PIN 码</button>
            <button v-if="activeProfile.has_pin" type="button" class="danger" @click="savePin(true)">
              取消锁定
            </button>
          </div>
        </div>
        <div v-if="pinMsg" class="ok-msg">{{ pinMsg }}</div>
        <div v-if="pinErr" class="err-msg">{{ pinErr }}</div>
      </section>

      <section class="section">
        <h4>新建家庭成员档案</h4>
        <div class="form-col">
          <input v-model="newId" type="text" placeholder="档案英文 ID（如 child-grade3）" />
          <input v-model="newName" type="text" placeholder="显示名称（如 小宝三年级）" />
          <select v-model="newStage">
            <option value="primary">小学系统学习（KIDS / PRIMARY）</option>
            <option value="junior">初中 / 中考（JUNIOR）</option>
            <option value="senior">高中 / 高考（SENIOR）</option>
            <option value="cet4">大学四六级（CET4 / CET6）</option>
            <option value="ielts">四六级 + 雅思托福（CET4 / CET6 / IELTS / TOEFL）</option>
          </select>
          <button type="button" class="primary" @click="handleCreateProfile">创建档案</button>
        </div>
        <div v-if="createMsg" class="ok-msg">{{ createMsg }}</div>
        <div v-if="createErr" class="err-msg">{{ createErr }}</div>
      </section>

      <section class="section">
        <h4>数据备份与离线缓存治理</h4>
        <p class="hint">
          推荐日常使用「轻量个人备份」（仅含 SQLite 学习进度 + 录音 + 自制教材，体积小秒级下载）；迁移整机可选完整全量包。
        </p>
        <div class="btn-row">
          <a class="btn-link" :href="buildBackupDownloadUrl('light')" download>
            ⚡ 轻量个人数据备份
          </a>
          <a class="btn-link" :href="buildBackupDownloadUrl('full')" download>
            📦 完整全量备份包
          </a>
        </div>
        <div v-if="cacheStats" class="cache-row">
          <span class="hint">
            离线语音缓存：{{ cacheStats.file_count }} 个文件 · {{ cacheStats.total_mb }} MB / {{ cacheStats.max_mb }} MB 上限（超限自动 LRU 淘汰）
          </span>
          <button type="button" :disabled="clearingCache || !cacheStats.file_count" @click="handleClearCache">
            {{ clearingCache ? '清理中...' : '🧹 一键清理语音缓存' }}
          </button>
        </div>
        <div v-if="cacheMsg" class="ok-msg">{{ cacheMsg }}</div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  z-index: 50;
}
.modal-box {
  width: 100%;
  max-width: 480px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.modal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.modal-head h3,
.section h4 {
  margin: 0 0 6px;
}
.section {
  padding-top: 12px;
  border-top: 1px solid var(--border);
}
.hint {
  margin: 0 0 10px;
  font-size: 13px;
  color: var(--muted);
}
.form-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.form-col input,
.form-col select {
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
  font: inherit;
}
.btn-row {
  display: flex;
  gap: 8px;
}
.ok-msg {
  margin-top: 6px;
  color: var(--success);
  font-size: 13px;
  font-weight: 600;
}
.err-msg {
  margin-top: 6px;
  color: var(--danger);
  font-size: 13px;
}
.btn-link {
  display: inline-block;
  text-decoration: none;
  padding: 8px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  color: inherit;
  font-size: 13.5px;
  background: var(--surface-subtle);
}
.btn-link:hover {
  background: var(--primary-soft);
}
</style>
