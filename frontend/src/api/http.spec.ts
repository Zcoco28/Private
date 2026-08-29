// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '../features/auth/store'
import { http } from './http'

describe('HTTP authentication handling', () => {
  beforeEach(() => {
    sessionStorage.clear()
    window.history.replaceState({}, '', '/login')
    setActivePinia(createPinia())
  })

  it('clears the session when the response interceptor receives 401', async () => {
    const auth = useAuthStore()
    auth.setToken('expired')
    const handler = (http.interceptors.response as unknown as { handlers: Array<{ rejected: (error: unknown) => Promise<never> }> }).handlers[0]

    await expect(handler.rejected({ response: { status: 401 } })).rejects.toEqual({ response: { status: 401 } })
    expect(auth.isAuthenticated).toBe(false)
  })
})
