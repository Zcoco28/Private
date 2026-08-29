// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'

const auth = vi.hoisted(() => ({ clearSession: vi.fn() }))

vi.mock('../features/auth/store', () => ({
  useAuthStore: () => auth,
}))

import WorkspaceLayout from './WorkspaceLayout.vue'

function mountLayout() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div>工单页</div>' } },
      { path: '/login', component: { template: '<div>登录页</div>' } },
    ],
  })
  const wrapper = mount(WorkspaceLayout, {
    global: {
      plugins: [router],
      stubs: {
        'el-icon': { template: '<span><slot /></span>' },
        'el-drawer': { template: '<section><slot /></section>' },
        'el-button': { template: '<button><slot /></button>' },
      },
    },
    slots: { default: '<p>工作内容</p>' },
  })
  return { router, wrapper }
}

describe('WorkspaceLayout', () => {
  it('renders the Chinese shell and keeps future navigation disabled', async () => {
    const { router, wrapper } = mountLayout()
    await router.push('/')
    await router.isReady()

    expect(wrapper.text()).toContain('智能客服工作台')
    expect(wrapper.text()).toContain('工单管理')
    expect(wrapper.text()).toContain('意图识别')
    expect(wrapper.text()).toContain('开发中')

    const futureMenu = wrapper.get('button[disabled]')
    await futureMenu.trigger('click')
    expect(router.currentRoute.value.path).toBe('/')
  })

  it('emits scrollToCreate and clears the session before returning to login', async () => {
    const { router, wrapper } = mountLayout()
    await router.push('/')
    await router.isReady()

    await wrapper.get('[data-test="new-ticket"]').trigger('click')
    expect(wrapper.emitted('scrollToCreate')).toHaveLength(1)

    await wrapper.get('[data-test="logout"]').trigger('click')
    await flushPromises()
    expect(auth.clearSession).toHaveBeenCalledTimes(1)
    expect(router.currentRoute.value.path).toBe('/login')
  })
})
