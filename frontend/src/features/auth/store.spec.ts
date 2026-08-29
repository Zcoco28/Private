// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { AxiosError } from 'axios'

vi.mock('../tickets/api', () => ({ login: vi.fn() }))

import { login } from '../tickets/api'
import { getLoginErrorMessage, useAuthStore } from './store'

describe('auth store', () => {
  beforeEach(() => {
    sessionStorage.clear()
    setActivePinia(createPinia())
  })

  it('restores and clears a persisted bearer token', () => {
    sessionStorage.setItem('customer-service.access-token', 'saved-token')
    const store = useAuthStore()
    store.restore()

    expect(store.isAuthenticated).toBe(true)
    expect(store.token).toBe('saved-token')
    store.clearSession()
    expect(store.isAuthenticated).toBe(false)
    expect(sessionStorage.getItem('customer-service.access-token')).toBeNull()
  })

  it('stores the token returned by login', async () => {
    vi.mocked(login).mockResolvedValueOnce({ access_token: 'new-token' })
    const store = useAuthStore()

    await store.login('agent', 'password')

    expect(store.token).toBe('new-token')
    expect(sessionStorage.getItem('customer-service.access-token')).toBe('new-token')
  })

  it.each([
    [Object.assign(new AxiosError('Unauthorized'), { response: { status: 401 } }), '账号或密码错误，请重新输入。'],
    [new AxiosError('Network Error'), '无法连接服务器，请确认后端服务已启动。'],
    [new Error('unexpected'), '登录失败，请稍后重试。'],
  ])('maps login errors without inferring authentication state', (error, message) => {
    expect(getLoginErrorMessage(error)).toBe(message)
  })
})
