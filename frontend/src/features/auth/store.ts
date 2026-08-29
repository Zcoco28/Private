import { defineStore } from 'pinia'
import axios from 'axios'
import { login as loginRequest } from '../tickets/api'

export const storageKey = 'customer-service.access-token'

export function getLoginErrorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 401) return '账号或密码错误，请重新输入。'
    if (!error.response) return '无法连接服务器，请确认后端服务已启动。'
  }
  return '登录失败，请稍后重试。'
}

export const useAuthStore = defineStore('auth', {
  state: () => ({ token: sessionStorage.getItem(storageKey) as string | null }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token),
  },
  actions: {
    restore() {
      this.token = sessionStorage.getItem(storageKey)
    },
    setToken(value: string) {
      this.token = value
      sessionStorage.setItem(storageKey, value)
    },
    clearSession() {
      this.token = null
      sessionStorage.removeItem(storageKey)
    },
    async login(username: string, password: string) {
      const result = await loginRequest(username, password)
      this.setToken(result.access_token)
    },
  },
})

export function getToken() {
  return useAuthStore().token
}

export function setToken(value: string) {
  useAuthStore().setToken(value)
}

export function clearSession() {
  useAuthStore().clearSession()
}
