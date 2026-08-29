// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import TicketTableCard from './TicketTableCard.vue'
import type { Ticket } from './api'

const tickets: Ticket[] = [
  {
    id: 7, title: '退款申请', description: '商品破损', channel: 'web', category: 'refund', department: 'after_sales',
    priority: 'urgent', confidence: 0.96, reason: '退款诉求', needs_review: false, created_at: '2026-08-12T00:00:00Z',
  },
  {
    id: 8, title: '查询物流', description: '没有更新', channel: 'phone', category: null, department: null,
    priority: null, confidence: null, reason: null, needs_review: null, created_at: '2026-08-12T01:00:00Z',
  },
]

const cardStub = { template: '<section><slot name="header" /><slot /></section>' }

function mountTable() {
  return mount(TicketTableCard, {
    props: { tickets, loading: false, page: 1, pageSize: 1, total: 2 },
    global: { stubs: { 'el-card': cardStub } },
  })
}

describe('TicketTableCard', () => {
  it('显示中文分类、部门、优先级与待分类状态', () => {
    const wrapper = mountTable()

    expect(wrapper.text()).toContain('退款问题')
    expect(wrapper.text()).toContain('售后服务')
    expect(wrapper.text()).toContain('紧急')
    expect(wrapper.text()).toContain('待分类')
    expect(wrapper.find('.priority-tag--urgent').exists()).toBe(true)
  })

  it('明确只筛选当前页，并按标题和渠道过滤当前 tickets', async () => {
    const wrapper = mountTable()

    expect(wrapper.text()).toContain('筛选当前页')
    await wrapper.get('[data-test="ticket-search"]').setValue('退款')
    expect(wrapper.text()).toContain('退款申请')
    expect(wrapper.text()).not.toContain('查询物流')

    await wrapper.get('[data-test="ticket-search"]').setValue('')
    await wrapper.get('[data-test="channel-filter"]').setValue('phone')
    expect(wrapper.text()).not.toContain('退款申请')
    expect(wrapper.text()).toContain('查询物流')
  })

  it('发出刷新、分页、AI 分类和人工修正事件', async () => {
    const wrapper = mountTable()

    await wrapper.get('[data-test="refresh-tickets"]').trigger('click')
    await wrapper.get('[data-test="classify-7"]').trigger('click')
    await wrapper.get('[data-test="correct-7"]').trigger('click')
    await wrapper.get('[data-test="next-page"]').trigger('click')

    expect(wrapper.emitted('refresh')).toHaveLength(1)
    expect(wrapper.emitted('classify')?.[0]).toEqual([tickets[0]])
    expect(wrapper.emitted('correct')?.[0]).toEqual([tickets[0]])
    expect(wrapper.emitted('pageChange')?.[0]).toEqual([2])
  })

  it('未知渠道使用中文回退文案而不回显后端值', async () => {
    const wrapper = mountTable()
    await wrapper.setProps({ tickets: [{ ...tickets[0], channel: 'partner_api' }] })

    expect(wrapper.text()).toContain('未知渠道')
    expect(wrapper.text()).not.toContain('partner_api')
  })
})
