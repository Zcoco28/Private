// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('./api', () => ({
  classifyTicket: vi.fn(),
  correctClassification: vi.fn(),
  createTicket: vi.fn(),
  getTicket: vi.fn(),
  getTask: vi.fn(),
  listTickets: vi.fn(),
}))
vi.mock('element-plus', () => ({ ElMessage: { success: vi.fn() } }))

import { ElMessage } from 'element-plus'
import TicketListView from './TicketListView.vue'
import TicketCreateCard from './TicketCreateCard.vue'
import TicketTableCard from './TicketTableCard.vue'
import ClassificationDialog from './ClassificationDialog.vue'
import { classifyTicket, correctClassification, createTicket, getTask, getTicket, listTickets } from './api'
import type { Classification, TaskStatus, Ticket, TicketPage } from './api'

const ticket: Ticket = {
  id: 7, title: '退款申请', description: '商品破损', channel: 'web', category: 'refund', department: 'after_sales',
  priority: 'medium', confidence: 0.9, reason: '退款诉求', needs_review: false, created_at: '2026-08-12T00:00:00Z',
}
const otherTicket: Ticket = { ...ticket, id: 8, title: '物流查询', category: 'logistics', department: 'logistics' }

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })
  return { promise, resolve, reject }
}

function task(status: TaskStatus) {
  return {
    id: 22, ticket_id: ticket.id, task_type: 'classification', status, error_message: null,
    created_at: '2026-08-12T00:00:00Z', started_at: '2026-08-12T00:00:01Z',
    finished_at: status === 'completed' ? '2026-08-12T00:00:02Z' : null,
  }
}

const workspaceStub = {
  emits: ['scrollToCreate'],
  template: '<section><button data-test="shell-new-ticket" @click="$emit(\'scrollToCreate\')">新建工单</button><slot /></section>',
}
const cardStub = { template: '<section><slot name="header" /><slot /></section>' }
const alertStub = { props: ['title'], template: '<div role="alert">{{ title }}</div>' }
const dialogStub = { props: ['modelValue', 'title'], template: '<section v-if="modelValue"><h2>{{ title }}</h2><slot /></section>' }

function mountView() {
  return mount(TicketListView, {
    global: { stubs: { WorkspaceLayout: workspaceStub, 'el-card': cardStub, 'el-alert': alertStub, 'el-dialog': dialogStub, TaskPollingStatus: true } },
  })
}

describe('TicketListView business orchestration', () => {
  beforeEach(() => {
    vi.mocked(listTickets).mockResolvedValue({ items: [ticket], total: 1, page: 1, page_size: 8 })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
    vi.clearAllMocks()
  })

  it('创建成功后回到第一页并刷新列表', async () => {
    vi.mocked(createTicket).mockResolvedValue({ ...ticket, id: 9 })
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketCreateCard).vm.$emit('submit', { title: '退款申请', channel: 'web', description: '商品破损' })
    await flushPromises()

    expect(createTicket).toHaveBeenCalledWith({ title: '退款申请', channel: 'web', description: '商品破损' })
    expect(listTickets).toHaveBeenLastCalledWith(1, 8)
    expect(listTickets).toHaveBeenCalledTimes(2)
    expect(ElMessage.success).toHaveBeenCalledWith('工单创建成功')
  })

  it('真实轮询完成后只刷新目标工单', async () => {
    vi.useFakeTimers()
    vi.mocked(classifyTicket).mockResolvedValue({ task_id: 22, status: 'pending' })
    vi.mocked(getTask).mockResolvedValueOnce(task('running')).mockResolvedValueOnce(task('completed'))
    vi.mocked(getTicket).mockResolvedValue({ ...ticket, category: 'technical', department: 'technical_support' })
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketTableCard).vm.$emit('classify', ticket)
    await flushPromises()
    await vi.runAllTimersAsync()
    await flushPromises()

    expect(getTicket).toHaveBeenCalledWith(ticket.id)
    expect((wrapper.vm as unknown as { tickets: Ticket[] }).tickets[0].category).toBe('technical')
    wrapper.unmount()
  })

  it('保存人工修正并更新当前页目标工单', async () => {
    const correction: Classification = {
      category: 'refund', department: 'after_sales', priority: 'urgent', confidence: 0.98, reason: '客户确认', needs_review: false,
    }
    vi.mocked(correctClassification).mockResolvedValue({ ...ticket, ...correction })
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketTableCard).vm.$emit('correct', ticket)
    await wrapper.vm.$nextTick()
    wrapper.getComponent(ClassificationDialog).vm.$emit('save', correction)
    await flushPromises()

    expect(correctClassification).toHaveBeenCalledWith(ticket.id, correction)
    expect((wrapper.vm as unknown as { tickets: Ticket[] }).tickets[0].priority).toBe('urgent')
    expect(ElMessage.success).toHaveBeenCalledWith('分类修正已保存')
  })

  it('分页事件加载对应服务端页', async () => {
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketTableCard).vm.$emit('pageChange', 2)
    await flushPromises()

    expect(listTickets).toHaveBeenLastCalledWith(2, 8)
  })

  it('较早分页请求晚返回时不会覆盖创建后刷新得到的第一页', async () => {
    const stalePage = deferred<TicketPage>()
    const freshTicket = { ...ticket, id: 9, title: '最新创建工单' }
    vi.mocked(listTickets)
      .mockResolvedValueOnce({ items: [ticket], total: 1, page: 1, page_size: 8 })
      .mockReturnValueOnce(stalePage.promise)
      .mockResolvedValueOnce({ items: [freshTicket], total: 1, page: 1, page_size: 8 })
    vi.mocked(createTicket).mockResolvedValue(freshTicket)
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketTableCard).vm.$emit('pageChange', 2)
    await Promise.resolve()
    wrapper.getComponent(TicketCreateCard).vm.$emit('submit', { title: freshTicket.title, channel: 'web', description: '新问题' })
    await flushPromises()

    expect((wrapper.vm as unknown as { page: number; tickets: Ticket[] }).page).toBe(1)
    expect((wrapper.vm as unknown as { tickets: Ticket[] }).tickets).toEqual([freshTicket])

    stalePage.resolve({ items: [otherTicket], total: 2, page: 2, page_size: 8 })
    await flushPromises()

    expect((wrapper.vm as unknown as { page: number; tickets: Ticket[] }).page).toBe(1)
    expect((wrapper.vm as unknown as { tickets: Ticket[] }).tickets).toEqual([freshTicket])
  })

  it('创建和修正请求只切换各自的忙碌状态', async () => {
    const pendingCreate = deferred<Ticket>()
    vi.mocked(createTicket).mockReturnValueOnce(pendingCreate.promise)
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketCreateCard).vm.$emit('submit', { title: '新工单', channel: 'web', description: '新问题' })
    await wrapper.vm.$nextTick()

    expect(wrapper.getComponent(TicketCreateCard).props('submitting')).toBe(true)
    expect(wrapper.getComponent(TicketTableCard).props('loading')).toBe(false)

    pendingCreate.resolve({ ...ticket, id: 9 })
    await flushPromises()

    const pendingCorrection = deferred<Ticket>()
    vi.mocked(correctClassification).mockReturnValueOnce(pendingCorrection.promise)
    wrapper.getComponent(TicketTableCard).vm.$emit('correct', ticket)
    await wrapper.vm.$nextTick()
    wrapper.getComponent(ClassificationDialog).vm.$emit('save', {
      category: 'refund', department: 'after_sales', priority: 'high', confidence: 0.9, reason: '人工确认', needs_review: false,
    })
    await wrapper.vm.$nextTick()

    expect(wrapper.getComponent(ClassificationDialog).props('loading')).toBe(true)
    expect(wrapper.getComponent(TicketCreateCard).props('submitting')).toBe(false)
    expect(wrapper.getComponent(TicketTableCard).props('loading')).toBe(false)

    pendingCorrection.resolve({ ...ticket, priority: 'high' })
    await flushPromises()
  })

  it('新的分类启动失败时保留并继续旧任务轮询', async () => {
    vi.useFakeTimers()
    const secondClassification = deferred<{ task_id: number; status: TaskStatus }>()
    vi.mocked(classifyTicket)
      .mockResolvedValueOnce({ task_id: 22, status: 'pending' })
      .mockReturnValueOnce(secondClassification.promise)
    vi.mocked(getTask).mockResolvedValueOnce(task('running')).mockResolvedValueOnce(task('completed'))
    vi.mocked(getTicket).mockResolvedValue({ ...ticket, category: 'technical', department: 'technical_support' })
    const wrapper = mountView()
    await flushPromises()

    wrapper.getComponent(TicketTableCard).vm.$emit('classify', ticket)
    await flushPromises()
    wrapper.getComponent(TicketTableCard).vm.$emit('classify', otherTicket)
    await wrapper.vm.$nextTick()

    expect((wrapper.vm as unknown as { classificationStarting: boolean }).classificationStarting).toBe(true)
    expect(wrapper.getComponent(TicketTableCard).props('loading')).toBe(false)

    secondClassification.reject(new Error('offline'))
    await flushPromises()
    await vi.runAllTimersAsync()
    await flushPromises()

    expect(getTicket).toHaveBeenCalledWith(ticket.id)
    expect((wrapper.vm as unknown as { classificationStarting: boolean }).classificationStarting).toBe(false)
    wrapper.unmount()
  })

  it('网络错误显示中文提示', async () => {
    vi.mocked(listTickets).mockRejectedValueOnce(new Error('offline'))
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toContain('工单加载失败，请稍后重试。')
  })

  it('壳层的新建工单事件会平滑滚动到创建卡片', async () => {
    const scrollIntoView = vi.fn()
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', { configurable: true, value: scrollIntoView })
    const wrapper = mountView()
    await flushPromises()

    await wrapper.get('[data-test="shell-new-ticket"]').trigger('click')

    expect(scrollIntoView).toHaveBeenCalledWith({ behavior: 'smooth' })
  })
})
