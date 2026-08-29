// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createRouter, createMemoryHistory } from 'vue-router'
import { AxiosError } from 'axios'

const auth = vi.hoisted(() => ({ login: vi.fn() }))

vi.mock('./store', async (importOriginal) => ({
  ...await importOriginal<typeof import('./store')>(),
  useAuthStore: () => auth,
}))

import LoginView from './LoginView.vue'
import LoginViewSource from './LoginView.vue?raw'

function mountLogin() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/login', component: LoginView },
      { path: '/', component: { template: '<div>首页</div>' } },
    ],
  })
  const wrapper = mount(LoginView, {
    global: {
      plugins: [router],
      stubs: {
        'el-card': { template: '<section><slot /></section>' },
        'el-alert': { props: ['title'], template: '<p role="alert">{{ title }}</p>' },
        'el-form': { template: '<form><slot /></form>' },
        'el-form-item': { props: ['label'], template: '<label>{{ label }}<slot /></label>' },
        'el-input': {
          props: ['modelValue', 'type', 'required', 'autocomplete'],
          template: '<input v-bind="$attrs" :value="modelValue" :type="type || \'text\'" :required="required" :autocomplete="autocomplete" :data-show-password="$attrs[\'show-password\'] !== undefined ? \'true\' : \'false\'" @input="$emit(\'update:modelValue\', $event.target.value)" />',
        },
        'el-button': {
          props: ['nativeType', 'loading', 'disabled'],
          template: '<button v-bind="$attrs" :type="nativeType" :disabled="disabled" :data-loading="loading ? \'true\' : \'false\'"><slot /></button>',
        },
        BrandMark: { template: '<div>智能客服工作台</div>' },
      },
    },
  })
  return { router, wrapper }
}

describe('LoginView', () => {
  afterEach(() => vi.clearAllMocks())

  it('renders exactly two credential inputs and no optional authentication controls', () => {
    const { wrapper } = mountLogin()

    expect(wrapper.text()).toContain('欢迎登录')
    expect(wrapper.text()).toContain('账号')
    expect(wrapper.text()).toContain('密码')
    expect(wrapper.text()).toContain('登录')
    const inputs = wrapper.findAll('input')
    expect(inputs).toHaveLength(2)
    expect(wrapper.get('[data-test="username-input"]').attributes('name')).toBe('username')
    expect(wrapper.get('[data-test="password-input"]').attributes('name')).toBe('password')
    expect(wrapper.findAll('a')).toHaveLength(0)
    expect(wrapper.findAll('button[type="submit"]')).toHaveLength(1)
    expect(wrapper.findAll('button')).toHaveLength(1)
    for (const prohibitedText of ['验证码', '记住我', '忘记密码', '注册', '企业微信', '第三方登录', '其他登录方式']) {
      expect(wrapper.text()).not.toContain(prohibitedText)
    }
  })

  it('forwards credential and accessible submit-state props to the Element controls', () => {
    const { wrapper } = mountLogin()

    const username = wrapper.get('[data-test="username-input"]')
    expect(username.attributes('type')).toBe('text')
    expect(username.attributes('required')).toBeDefined()
    expect(username.attributes('autocomplete')).toBe('username')

    const password = wrapper.get('[data-test="password-input"]')
    expect(password.attributes('type')).toBe('password')
    expect(password.attributes('data-show-password')).toBe('true')
    expect(password.attributes('required')).toBeDefined()
    expect(password.attributes('autocomplete')).toBe('current-password')

    const submit = wrapper.get('[data-test="login-submit"]')
    expect(submit.attributes('type')).toBe('submit')
    expect(submit.attributes('data-loading')).toBe('false')
    expect(submit.attributes('aria-busy')).toBe('false')
    expect(submit.attributes('disabled')).toBeUndefined()
  })

  it('uses a single-column layout before the two-column minimum can fit', () => {
    expect(LoginViewSource).toContain('grid-template-columns: minmax(390px, 1.08fr) minmax(360px, .92fr)')
    expect(LoginViewSource).toContain('@media (max-width: 815px)')
    expect(LoginViewSource).toContain('.login-shell { display: block; min-height: 0; }')
  })

  it('binds the submit busy state in the production login button', () => {
    expect(LoginViewSource).toContain(':aria-busy="submitting"')
  })

  it.each([
    [Object.assign(new AxiosError('Unauthorized'), { response: { status: 401 } }), '账号或密码错误，请重新输入。'],
    [new AxiosError('Network Error'), '无法连接服务器，请确认后端服务已启动。'],
    [new Error('unexpected'), '登录失败，请稍后重试。'],
  ])('shows the appropriate login failure message', async (loginError, message) => {
    auth.login.mockRejectedValueOnce(loginError)
    const { wrapper } = mountLogin()

    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe(message)
  })

  it('ignores a concurrent submit while the first login request is pending', async () => {
    let rejectLogin!: (reason: unknown) => void
    const pendingLogin = new Promise<never>((_, reject) => { rejectLogin = reject })
    auth.login.mockReturnValueOnce(pendingLogin)
    const { wrapper } = mountLogin()

    await wrapper.get('form').trigger('submit')
    await wrapper.get('form').trigger('submit')
    await nextTick()

    expect(auth.login).toHaveBeenCalledTimes(1)
    expect(wrapper.get('[data-test="login-submit"]').attributes('data-loading')).toBe('true')
    expect(wrapper.get('[data-test="login-submit"]').attributes('aria-busy')).toBe('true')
    expect(wrapper.get('[data-test="login-submit"]').attributes('disabled')).toBeDefined()

    rejectLogin(new Error('unexpected'))
    await flushPromises()

    expect(wrapper.get('[role="alert"]').text()).toBe('登录失败，请稍后重试。')
    expect(wrapper.get('[data-test="login-submit"]').attributes('data-loading')).toBe('false')
    expect(wrapper.get('[data-test="login-submit"]').attributes('aria-busy')).toBe('false')
    expect(wrapper.get('[data-test="login-submit"]').attributes('disabled')).toBeUndefined()
  })
})
