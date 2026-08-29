<script setup lang="ts">
import { onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { ElMessage } from 'element-plus'
import WorkspaceLayout from '../../layouts/WorkspaceLayout.vue'
import TaskPollingStatus from '../tasks/TaskPollingStatus.vue'
import { useTaskPolling } from '../tasks/useTaskPolling'
import ClassificationDialog from './ClassificationDialog.vue'
import TicketCreateCard from './TicketCreateCard.vue'
import TicketTableCard from './TicketTableCard.vue'
import {
  classifyTicket,
  correctClassification,
  createTicket,
  getTicket,
  listTickets,
  type Classification,
  type Ticket,
  type TicketCreate,
} from './api'

const tickets = ref<Ticket[]>([])
const listLoading = ref(false)
const createSubmitting = ref(false)
const classificationStarting = ref(false)
const correctionSaving = ref(false)
const error = ref('')
const page = ref(1)
const pageSize = 8
const total = ref(0)
const createFormKey = ref(0)
const createCardSection = ref<HTMLElement | null>(null)
// Keep the composable object raw so Vue does not unwrap its nested refs.
const activePoller = shallowRef<ReturnType<typeof useTaskPolling>>()
const activeTicketId = ref<number>()
const selectedTicket = ref<Ticket | null>(null)
const isCorrectionDialogOpen = ref(false)
let unmounted = false
let loadGeneration = 0

async function loadTickets() {
  const requestGeneration = ++loadGeneration
  listLoading.value = true
  error.value = ''
  try {
    const result = await listTickets(page.value, pageSize)
    if (unmounted || requestGeneration !== loadGeneration) return
    tickets.value = result.items
    total.value = result.total
  } catch {
    if (!unmounted && requestGeneration === loadGeneration) error.value = '工单加载失败，请稍后重试。'
  } finally {
    if (!unmounted && requestGeneration === loadGeneration) listLoading.value = false
  }
}

async function submitTicket(payload: TicketCreate) {
  if (createSubmitting.value) return
  createSubmitting.value = true
  error.value = ''
  try {
    await createTicket(payload)
    if (unmounted) return
    page.value = 1
    await loadTickets()
    if (unmounted) return
    createFormKey.value += 1
    ElMessage.success('工单创建成功')
  } catch {
    if (!unmounted) error.value = '工单创建失败，请稍后重试。'
  } finally {
    if (!unmounted) createSubmitting.value = false
  }
}

async function startClassification(ticket: Ticket) {
  if (classificationStarting.value) return
  classificationStarting.value = true
  error.value = ''
  try {
    const task = await classifyTicket(ticket.id)
    if (unmounted) return
    activePoller.value?.stop()
    activeTicketId.value = ticket.id
    activePoller.value = useTaskPolling(task.task_id, 1000)
  } catch {
    if (!unmounted) error.value = 'AI 分类启动失败，请稍后重试。'
  } finally {
    if (!unmounted) classificationStarting.value = false
  }
}

function openCorrection(ticket: Ticket) {
  selectedTicket.value = ticket
  isCorrectionDialogOpen.value = true
}

async function saveCorrection(classification: Classification) {
  if (!selectedTicket.value || correctionSaving.value) return
  correctionSaving.value = true
  error.value = ''
  const ticketId = selectedTicket.value.id
  try {
    const corrected = await correctClassification(ticketId, classification)
    if (unmounted) return
    const index = tickets.value.findIndex((ticket) => ticket.id === corrected.id)
    if (index >= 0) tickets.value[index] = corrected
    isCorrectionDialogOpen.value = false
    selectedTicket.value = null
    ElMessage.success('分类修正已保存')
  } catch {
    if (!unmounted) error.value = '分类修正保存失败，请稍后重试。'
  } finally {
    if (!unmounted) correctionSaving.value = false
  }
}

async function changePage(nextPage: number) {
  page.value = nextPage
  await loadTickets()
}

function scrollToCreate() {
  createCardSection.value?.scrollIntoView({ behavior: 'smooth' })
}

onMounted(() => { void loadTickets() })

onUnmounted(() => {
  unmounted = true
  activePoller.value?.stop()
})

watch(() => activePoller.value?.status.value, (status) => {
  if (status !== 'completed' || !activeTicketId.value) return
  const ticketId = activeTicketId.value
  activeTicketId.value = undefined
  void getTicket(ticketId).then((updated) => {
    if (unmounted) return
    const index = tickets.value.findIndex((item) => item.id === updated.id)
    if (index >= 0) tickets.value[index] = updated
  }).catch(() => {
    if (!unmounted) error.value = '分类已完成，但工单更新失败，请刷新列表。'
  })
})
</script>

<template>
  <WorkspaceLayout @scroll-to-create="scrollToCreate">
    <div class="ticket-page" aria-labelledby="ticket-heading">
      <header class="page-heading">
        <div><p class="eyebrow">客户服务工作台</p><h1 id="ticket-heading">工单管理</h1><p>集中创建、分类并修正客户工单。</p></div>
      </header>

      <el-alert v-if="error" :title="error" type="error" show-icon role="alert" class="notice" />

      <section ref="createCardSection" class="create-section">
        <TicketCreateCard :key="createFormKey" :submitting="createSubmitting" @submit="submitTicket" />
      </section>

      <TicketTableCard
        :tickets="tickets"
        :loading="listLoading"
        :page="page"
        :page-size="pageSize"
        :total="total"
        @classify="startClassification"
        @correct="openCorrection"
        @page-change="changePage"
        @refresh="loadTickets"
      />

      <TaskPollingStatus v-if="activePoller" :poller="activePoller" />

      <ClassificationDialog
        v-model="isCorrectionDialogOpen"
        :ticket="selectedTicket"
        :loading="correctionSaving"
        @save="saveCorrection"
      />
    </div>
  </WorkspaceLayout>
</template>

<style scoped>
.ticket-page { display: grid; gap: 22px; }.page-heading { align-items: end; display: flex; justify-content: space-between; }.page-heading h1 { color: var(--workspace-title); font-size: clamp(26px, 3vw, 34px); line-height: 1.2; margin: 3px 0 8px; }.page-heading p { color: var(--workspace-muted); margin: 0; }.page-heading .eyebrow { color: var(--workspace-primary); font-size: 12px; font-weight: 700; letter-spacing: .12em; }.notice { margin: 0; }.create-section { scroll-margin-top: 88px; }
@media (max-width: 640px) { .ticket-page { gap: 16px; }.page-heading h1 { font-size: 26px; }.create-section { scroll-margin-top: 76px; } }
</style>
