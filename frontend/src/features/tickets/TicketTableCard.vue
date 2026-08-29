<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Ticket } from './api'
import { categoryLabels, channelLabels, departmentLabels, labelFor, priorityLabels } from './labels'

const props = defineProps<{
  tickets: Ticket[]
  loading: boolean
  page: number
  pageSize: number
  total: number
}>()

const emit = defineEmits<{
  classify: [ticket: Ticket]
  correct: [ticket: Ticket]
  pageChange: [page: number]
  refresh: []
}>()

const query = ref('')
const channel = ref('')

const filteredTickets = computed(() => {
  const keyword = query.value.trim().toLocaleLowerCase()
  return props.tickets.filter((ticket) => {
    const matchesTitle = !keyword || ticket.title.toLocaleLowerCase().includes(keyword)
    const matchesChannel = !channel.value || ticket.channel === channel.value
    return matchesTitle && matchesChannel
  })
})

const pageCount = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))
</script>

<template>
  <el-card class="table-card" aria-live="polite">
    <template #header>
      <div class="card-heading">
        <div><strong>工单列表</strong><p>共 {{ total }} 条工单</p></div>
        <button type="button" class="refresh-button" data-test="refresh-tickets" :disabled="loading" @click="emit('refresh')">刷新列表</button>
      </div>
    </template>

    <div class="toolbar">
      <label class="toolbar-field"><span>搜索标题</span><input v-model="query" data-test="ticket-search" type="search" placeholder="输入工单标题"></label>
      <label class="toolbar-field"><span>渠道筛选</span><select v-model="channel" data-test="channel-filter"><option value="">全部渠道</option><option v-for="(label, value) in channelLabels" :key="value" :value="value">{{ label }}</option></select></label>
      <small>筛选当前页</small>
    </div>

    <p v-if="loading" class="state-copy" role="status">正在加载工单…</p>
    <p v-else-if="!filteredTickets.length" class="state-copy">当前页没有符合条件的工单。</p>
    <div v-else class="table-scroll" tabindex="0" aria-label="工单表格，可横向滚动">
      <table>
        <thead><tr><th>编号</th><th>标题</th><th>渠道</th><th>分类</th><th>负责部门</th><th>优先级</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="ticket in filteredTickets" :key="ticket.id">
            <td>#{{ ticket.id }}</td>
            <td class="ticket-title">{{ ticket.title }}</td>
            <td>{{ labelFor(channelLabels, ticket.channel, '未知渠道') }}</td>
            <td>{{ labelFor(categoryLabels, ticket.category, '待分类') }}</td>
            <td>{{ labelFor(departmentLabels, ticket.department, '待分配') }}</td>
            <td><span v-if="ticket.priority" class="priority-tag" :class="`priority-tag--${ticket.priority}`">{{ labelFor(priorityLabels, ticket.priority, '—') }}</span><span v-else>—</span></td>
            <td><div class="row-actions"><button type="button" class="action action--primary" :data-test="`classify-${ticket.id}`" :disabled="loading" @click="emit('classify', ticket)">AI 分类</button><button type="button" class="action" :data-test="`correct-${ticket.id}`" :disabled="loading" @click="emit('correct', ticket)">人工修正</button></div></td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="total > pageSize" class="pagination" aria-label="工单分页">
      <button type="button" :disabled="loading || page <= 1" @click="emit('pageChange', page - 1)">上一页</button>
      <span>第 {{ page }} / {{ pageCount }} 页</span>
      <button type="button" data-test="next-page" :disabled="loading || page >= pageCount" @click="emit('pageChange', page + 1)">下一页</button>
    </div>
  </el-card>
</template>

<style scoped>
.card-heading { align-items: center; display: flex; gap: 16px; justify-content: space-between; }.card-heading strong { color: var(--workspace-title); font-size: 18px; }.card-heading p { color: var(--workspace-muted); font-size: 13px; margin: 5px 0 0; }.refresh-button,.action,.pagination button { background: #fff; border: 1px solid #d9e1ec; border-radius: 7px; color: var(--workspace-text); cursor: pointer; min-height: 36px; padding: 0 13px; }.refresh-button:disabled,.action:disabled,.pagination button:disabled { cursor: not-allowed; opacity: .5; }
.toolbar { align-items: end; display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 18px; }.toolbar-field { color: var(--workspace-title); display: grid; font-size: 13px; font-weight: 600; gap: 6px; }.toolbar-field input,.toolbar-field select { border: 1px solid #d9e1ec; border-radius: 8px; min-height: 40px; min-width: 180px; padding: 8px 10px; }.toolbar small { color: var(--workspace-muted); margin: 0 0 10px 2px; }
.table-scroll { overflow-x: auto; overscroll-behavior-inline: contain; width: 100%; }.table-scroll:focus { outline: 2px solid rgb(40 120 240 / 35%); outline-offset: 2px; }table { border-collapse: collapse; min-width: 900px; width: 100%; }th,td { border-bottom: 1px solid var(--workspace-border); padding: 14px 12px; text-align: left; }th { color: var(--workspace-muted); font-size: 12px; font-weight: 600; white-space: nowrap; }td { color: var(--workspace-text); font-size: 14px; }.ticket-title { color: var(--workspace-title); font-weight: 600; }.row-actions { display: flex; gap: 8px; white-space: nowrap; }.action { min-height: 34px; padding: 0 10px; }.action--primary { border-color: rgb(40 120 240 / 30%); color: var(--workspace-primary); }
.priority-tag { border-radius: 999px; display: inline-block; font-size: 12px; font-weight: 700; min-width: 42px; padding: 4px 10px; text-align: center; }.priority-tag--low { background: #e9f8ef; color: #278153; }.priority-tag--medium { background: #fff4da; color: #a76a00; }.priority-tag--high { background: #ffe8d9; color: #c45214; }.priority-tag--urgent { background: #fee4e6; color: #b4232c; }.state-copy { color: var(--workspace-muted); margin: 28px 0; text-align: center; }.pagination { align-items: center; display: flex; gap: 14px; justify-content: flex-end; margin-top: 18px; }.pagination span { color: var(--workspace-muted); font-size: 13px; }
@media (max-width: 640px) { .card-heading { align-items: flex-start; }.refresh-button { min-height: 40px; }.toolbar { align-items: stretch; display: grid; grid-template-columns: 1fr; }.toolbar-field input,.toolbar-field select { min-width: 0; width: 100%; }.toolbar small { margin: 0; }.pagination { justify-content: space-between; }.pagination button { min-height: 42px; }.row-actions .action { min-height: 40px; } }
</style>
