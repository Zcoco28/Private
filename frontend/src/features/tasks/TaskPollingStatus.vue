<script setup lang="ts">
import { computed, onUnmounted, type PropType } from 'vue'
import type { useTaskPolling } from './useTaskPolling'
import { labelFor, taskStatusLabels } from '../tickets/labels'

type TaskPoller = ReturnType<typeof useTaskPolling>

const props = defineProps({
  poller: { type: Object as PropType<TaskPoller>, required: true },
})

const statusLabel = computed(() => labelFor(taskStatusLabels, props.poller.status.value, '等待中'))

onUnmounted(() => props.poller.stop())
</script>

<template>
  <section class="task-status" aria-live="polite">
    <p role="status">AI 分类任务：{{ statusLabel }}</p>
    <p v-if="poller.error.value" role="alert">任务处理失败，请重新发起分类。</p>
    <div v-if="poller.networkError.value" role="alert">
      <p>任务状态暂时无法获取，请检查网络后重试。</p>
      <button type="button" @click="poller.retry">重新检查</button>
    </div>
  </section>
</template>

<style scoped>
.task-status { background: #eef6ff; border: 1px solid #cfe2ff; border-radius: 10px; color: var(--workspace-title); padding: 12px 16px; }.task-status p { margin: 0; }.task-status [role="alert"] { color: #b4232c; margin-top: 8px; }.task-status button { background: #fff; border: 1px solid #c9d8ec; border-radius: 7px; color: var(--workspace-primary); cursor: pointer; margin-top: 8px; min-height: 36px; padding: 0 14px; }
</style>
