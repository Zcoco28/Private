// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import TicketCreateCard from './TicketCreateCard.vue'

const cardStub = { template: '<section><slot name="header" /><slot /></section>' }

describe('TicketCreateCard', () => {
  it('使用中文字段提交后端枚举值', async () => {
    const wrapper = mount(TicketCreateCard, {
      props: { submitting: false },
      global: { stubs: { 'el-card': cardStub } },
    })

    expect(wrapper.text()).toContain('新建工单')
    expect(wrapper.text()).toContain('工单标题')
    expect(wrapper.text()).toContain('来源渠道')
    expect(wrapper.text()).toContain('工单描述')
    expect(wrapper.text()).toContain('提交工单')
    expect(wrapper.text()).toContain('重置')

    await wrapper.get('[data-test="ticket-title"]').setValue('申请退款')
    await wrapper.get('[data-test="ticket-channel"]').setValue('web')
    await wrapper.get('[data-test="ticket-description"]').setValue('商品破损，请退款')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('submit')?.[0]).toEqual([{
      title: '申请退款',
      channel: 'web',
      description: '商品破损，请退款',
    }])
  })

  it('点击重置会清空内容并把渠道恢复为网页', async () => {
    const wrapper = mount(TicketCreateCard, {
      props: { submitting: false },
      global: { stubs: { 'el-card': cardStub } },
    })

    await wrapper.get('[data-test="ticket-title"]').setValue('来电咨询')
    await wrapper.get('[data-test="ticket-channel"]').setValue('phone')
    await wrapper.get('[data-test="ticket-description"]').setValue('咨询进度')
    await wrapper.get('[data-test="reset-ticket"]').trigger('click')

    expect((wrapper.get('[data-test="ticket-title"]').element as HTMLInputElement).value).toBe('')
    expect((wrapper.get('[data-test="ticket-channel"]').element as HTMLSelectElement).value).toBe('web')
    expect((wrapper.get('[data-test="ticket-description"]').element as HTMLTextAreaElement).value).toBe('')
    expect(wrapper.emitted('reset')).toHaveLength(1)
  })
})
