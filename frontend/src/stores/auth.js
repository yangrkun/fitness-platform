import { defineStore } from 'pinia'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('fitness_token') || '',
    username: localStorage.getItem('fitness_username') || '',
    userId: Number(localStorage.getItem('fitness_user_id')) || 0,
    isAdmin: localStorage.getItem('fitness_is_admin') === '1',
    adminChecked: false
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token)
  },
  actions: {
    setAuth(token, username, userId = 0) {
      this.token = token
      this.username = username
      this.userId = Number(userId) || 0
      this.isAdmin = false
      this.adminChecked = false
      localStorage.setItem('fitness_token', token)
      localStorage.setItem('fitness_username', username)
      localStorage.removeItem('fitness_is_admin')
      if (this.userId) localStorage.setItem('fitness_user_id', String(this.userId))
    },
    setAdmin(value) {
      this.isAdmin = Boolean(value)
      this.adminChecked = true
      if (this.isAdmin) localStorage.setItem('fitness_is_admin', '1')
      else localStorage.removeItem('fitness_is_admin')
    },
    setUsername(name) {
      this.username = name
      localStorage.setItem('fitness_username', name)
    },
    logout() {
      this.token = ''
      this.username = ''
      this.userId = 0
      this.isAdmin = false
      this.adminChecked = false
      localStorage.removeItem('fitness_token')
      localStorage.removeItem('fitness_username')
      localStorage.removeItem('fitness_user_id')
      localStorage.removeItem('fitness_is_admin')
    }
  }
})
