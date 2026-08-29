<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import type { Classification, Ticket } from './api'
import { categoryLabels, departmentLabels, priorityLabels } from './labels'

const props = defineProps<{
  modelValue: boolean
  ticket: Ticket | null
  loading: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  save: [classification: Classification]
}>()

const form = reactive<Omit<Classification, 'confidence'> & { confidence: number | string }>({
  category: 'other', department: 'customer_service', priority: 'medium', confidence: 0.8, reason: '', needs_review: true,
})

function isValidConfidence(value: number | string): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1
}

const confidenceValid = computed(() => isValidConfidence(form.confidence))

function syncTicket() {
  if (!props.ticket) return
  Object.assign(form, {
    category: props.ticket.category || 'other',
    department: props.ticket.department || 'customer_service',
    priority: props.ticket.priority || 'medium',
    confidence: props.ticket.confidence ?? 0.8,
    reason: props.ticket.reason || '',
    needs_review: props.ticket.needs_review ?? true,
  })
}

function save() {
  const confidence = form.confidence
  if (!isValidConfidence(confidence)) return
  emit('save', { ...form, confidence })
}

watch([() => props.ticket, () => props.modelValue], syncTicket, { immediate: true })
</script>

<template>
  <el-dialog :model-value="modelValue" title="人工修正分类" width="min(680px, 95vw)" @update:model-value="emit('update:modelValue', $event)">
    <p v-if="ticket" class="dialog-intro">正在修正工单 #{{ ticket.id }}：{{ ticket.title }}</p>
    <form class="classification-form" @submit.prevent="save">
      <label><span>问题分类</span><select v-model="form.category" data-test="classification-category"><option v-for="(label, value) in categoryLabels" :key="value" :value="value">{{ label }}</option></select></label>
      <label><span>负责部门</span><select v-model="form.department" data-test="classification-department"><option v-for="(label, value) in departmentLabels" :key="value" :value="value">{{ label }}</option></select></label>
      <label><span>优先级</span><select v-model="form.priority" data-test="classification-priority"><option v-for="(label, value) in priorityLabels" :key="value" :value="value">{{ label }}</option></select></label>
      <label><span>置信度</span><input v-model.number="form.confidence" data-test="classification-confidence" type="number" min="0" max="1" step="0.01" required><small v-if="!confidenceValid" class="validation-error">请输入 0 到 1 之间的置信度。</small></label>
      <label class="wide"><span>修正理由</span><textarea v-model="form.reason" data-test="classification-reason" required rows="3" placeholder="请说明人工修正依据" /></label>
      <label class="review wide"><input v-model="form.needs_review" data-test="classification-review" type="checkbox"><span>仍需复核</span></label>
      <div class="dialog-actions wide"><button type="button" data-test="cancel-correction" :disabled="loading" @click="emit('update:modelValue', false)">取消</button><button type="submit" class="save" :disabled="loading || !confidenceValid">{{ loading ? '正在保存…' : '保存修正' }}</button></div>
    </form>
  </el-dialog>
</template>

<style scoped>
.dialog-intro { background: #f5f8fc; border-radius: 8px; color: var(--workspace-muted); font-size: 13px; margin: 0 0 18px; padding: 10px 12px; }.classification-form { display: grid; gap: 16px; grid-template-columns: repeat(3, minmax(0, 1fr)); }.classification-form label { color: var(--workspace-title); display: grid; font-size: 13px; font-weight: 600; gap: 7px; }.classification-form input,.classification-form select,.classification-form textarea { border: 1px solid #d9e1ec; border-radius: 8px; color: var(--workspace-text); min-height: 40px; padding: 8px 10px; width: 100%; }.classification-form textarea { resize: vertical; }.wide { grid-column: 1 / -1; }.classification-form .review { align-items: center; display: flex; font-weight: 500; }.classification-form .review input { min-height: auto; width: auto; }.dialog-actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 4px; }.dialog-actions button { background: #fff; border: 1px solid #d9e1ec; border-radius: 8px; cursor: pointer; min-height: 40px; padding: 0 18px; }.dialog-actions .save { background: var(--workspace-primary); border-color: var(--workspace-primary); color: #fff; }.dialog-actions button:disabled { cursor: not-allowed; opacity: .6; }
.validation-error { color: #b4232c; font-size: 12px; font-weight: 500; }
@media (max-width: 640px) { .classification-form { grid-template-columns: 1fr; }.wide { grid-column: auto; }.dialog-actions { display: grid; grid-template-columns: 1fr 1fr; }.dialog-actions button { width: 100%; } }
</style>
