// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'

import ClassificationDialog from './ClassificationDialog.vue'
import type { Ticket } from './api'

const ticket: Ticket = {
  id: 7, title: '退款申请', description: '商品破损', channel: 'web', category: 'refund', department: 'after_sales',
  priority: 'medium', confidence: 0.9, reason: '退款诉求', needs_review: false, created_at: '2026-08-12T00:00:00Z',
}

const dialogStub = {
  props: ['modelValue', 'title'],
  template: '<section v-if="modelValue"><h2>{{ title }}</h2><slot /></section>',
}

describe('ClassificationDialog', () => {
  it('显示中文选项，但保存英文后端枚举值', async () => {
    const wrapper = mount(ClassificationDialog, {
      props: { modelValue: true, ticket, loading: false },
      global: { stubs: { 'el-dialog': dialogStub } },
    })

    expect(wrapper.text()).toContain('人工修正分类')
    expect(wrapper.text()).toContain('退款问题')
    expect(wrapper.text()).toContain('售后服务')
    expect(wrapper.text()).toContain('紧急')

    await wrapper.get('[data-test="classification-category"]').setValue('refund')
    await wrapper.get('[data-test="classification-department"]').setValue('after_sales')
    await wrapper.get('[data-test="classification-priority"]').setValue('urgent')
    await wrapper.get('[data-test="classification-confidence"]').setValue('0.88')
    await wrapper.get('[data-test="classification-reason"]').setValue('客户明确申请退款')
    await wrapper.get('[data-test="classification-review"]').setValue(true)
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')?.[0]).toEqual([{
      category: 'refund', department: 'after_sales', priority: 'urgent', confidence: 0.88,
      reason: '客户明确申请退款', needs_review: true,
    }])
  })

  it('取消时关闭对话框', async () => {
    const wrapper = mount(ClassificationDialog, {
      props: { modelValue: true, ticket, loading: false },
      global: { stubs: { 'el-dialog': dialogStub } },
    })

    await wrapper.get('[data-test="cancel-correction"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual([false])
  })

  it('置信度为空时不保存并显示中文校验提示', async () => {
    const wrapper = mount(ClassificationDialog, {
      props: { modelValue: true, ticket, loading: false },
      global: { stubs: { 'el-dialog': dialogStub } },
    })

    await wrapper.get('[data-test="classification-confidence"]').setValue('')
    await wrapper.get('form').trigger('submit')

    expect(wrapper.emitted('save')).toBeUndefined()
    expect(wrapper.text()).toContain('请输入 0 到 1 之间的置信度。')
    expect(wrapper.get('button[type="submit"]').attributes('disabled')).toBeDefined()
  })
})
