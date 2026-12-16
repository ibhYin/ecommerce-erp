import { defineStore } from 'pinia'
import { apiPost } from '@/api/http'

export interface UserInfo {
  id: number
  username: string
  real_name: string | null
}

interface LoginData {
  access_token: string
  refresh_token: string
  user: UserInfo
  permissions: string[]
}

const TOKEN_KEY = 'erp_access_token'
const USER_KEY = 'erp_user'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: JSON.parse(localStorage.getItem(USER_KEY) || 'null') as UserInfo | null,
    permissions: JSON.parse(localStorage.getItem('erp_permissions') || '[]') as string[],
  }),
  getters: {
    isLoggedIn: (state) => !!state.token,
  },
  actions: {
    hasPermission(code: string): boolean {
      return this.permissions.includes(code)
    },
    async login(username: string, password: string) {
      const body = await apiPost<LoginData>('/auth/login', { username, password })
      this.token = body.data.access_token
      this.user = body.data.user
      this.permissions = body.data.permissions
      localStorage.setItem(TOKEN_KEY, this.token)
      localStorage.setItem(USER_KEY, JSON.stringify(this.user))
      localStorage.setItem('erp_permissions', JSON.stringify(this.permissions))
    },
    logout() {
      this.token = ''
      this.user = null
      this.permissions = []
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      localStorage.removeItem('erp_permissions')
    },
  },
})
