<script setup lang="ts">
import { reactive } from 'vue'
import type { TicketCreate } from './api'
import { channelLabels } from './labels'

defineProps<{ submitting: boolean }>()

const emit = defineEmits<{
  submit: [payload: TicketCreate]
  reset: []
}>()

const form = reactive<TicketCreate>({ title: '', channel: 'web', description: '' })

function resetForm() {
  Object.assign(form, { title: '', channel: 'web', description: '' })
  emit('reset')
}

function submitForm() {
  emit('submit', { title: form.title, channel: form.channel, description: form.description })
}
</script>

<template>
  <el-card class="create-card" aria-label="新建工单">
    <template #header>
      <div class="card-heading">
        <div>
          <strong>新建工单</strong>
          <p>记录客户诉求，提交后可立即发起 AI 分类。</p>
        </div>
      </div>
    </template>

    <form class="create-form" @submit.prevent="submitForm">
      <label class="form-field">
        <span>工单标题</span>
        <input v-model="form.title" data-test="ticket-title" required placeholder="请输入简明标题">
      </label>
      <label class="form-field">
        <span>来源渠道</span>
        <select v-model="form.channel" data-test="ticket-channel">
          <option v-for="(label, value) in channelLabels" :key="value" :value="value">{{ label }}</option>
        </select>
      </label>
      <label class="form-field form-field--wide">
        <span>工单描述</span>
        <textarea v-model="form.description" data-test="ticket-description" required rows="3" placeholder="请描述客户问题和期望处理结果" />
      </label>
      <div class="form-actions">
        <button type="button" class="button button--secondary" data-test="reset-ticket" :disabled="submitting" @click="resetForm">重置</button>
        <button type="submit" class="button button--primary" :disabled="submitting">{{ submitting ? '正在提交…' : '提交工单' }}</button>
      </div>
    </form>
  </el-card>
</template>

<style scoped>
.card-heading strong { color: var(--workspace-title); font-size: 18px; }.card-heading p { color: var(--workspace-muted); font-size: 13px; margin: 6px 0 0; }
.create-form { display: grid; gap: 18px; grid-template-columns: minmax(0, 2fr) minmax(180px, 1fr); }.form-field { color: var(--workspace-title); display: grid; font-size: 14px; font-weight: 600; gap: 8px; }.form-field--wide { grid-column: 1 / -1; }
.form-field input,.form-field select,.form-field textarea { background: #fff; border: 1px solid #d9e1ec; border-radius: 8px; color: var(--workspace-text); min-height: 42px; outline: none; padding: 10px 12px; transition: border-color .2s, box-shadow .2s; width: 100%; }.form-field textarea { min-height: 86px; resize: vertical; }.form-field input:focus,.form-field select:focus,.form-field textarea:focus { border-color: var(--workspace-primary); box-shadow: 0 0 0 3px rgb(40 120 240 / 12%); }
.form-actions { display: flex; gap: 10px; grid-column: 1 / -1; justify-content: flex-end; }.button { border: 1px solid transparent; border-radius: 8px; cursor: pointer; min-height: 40px; padding: 0 20px; }.button:disabled { cursor: not-allowed; opacity: .6; }.button--primary { background: var(--workspace-primary); color: #fff; }.button--secondary { background: #fff; border-color: #d9e1ec; color: var(--workspace-text); }
@media (max-width: 640px) { .create-form { grid-template-columns: 1fr; }.form-field--wide,.form-actions { grid-column: auto; }.form-actions { display: grid; grid-template-columns: 1fr 1fr; }.button { width: 100%; } }
</style>
