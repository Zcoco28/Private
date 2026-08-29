// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import router from './index'
import { useAuthStore } from '../features/auth/store'

describe('router auth guard', () => {
  beforeEach(() => {
    sessionStorage.clear()
    setActivePinia(createPinia())
  })

  it('redirects unauthenticated visitors to login and allows authenticated visitors through', async () => {
    await router.push('/')
    expect(router.currentRoute.value.path).toBe('/login')

    useAuthStore().setToken('token')
    await router.push('/')
    expect(router.currentRoute.value.path).toBe('/')
  })
})
