import { defineStore } from 'pinia'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('fitness_token') || '',
    username: localStorage.getItem('fitness_username') || '',
    userId: Number(localStorage.getItem('fitness_user_id')) || 0
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token)
  },
  actions: {
    setAuth(token, username, userId = 0) {
      this.token = token
      this.username = username
      this.userId = Number(userId) || 0
      localStorage.setItem('fitness_token', token)
      localStorage.setItem('fitness_username', username)
      if (this.userId) localStorage.setItem('fitness_user_id', String(this.userId))
    },
    logout() {
      this.token = ''
      this.username = ''
      this.userId = 0
      localStorage.removeItem('fitness_token')
      localStorage.removeItem('fitness_username')
      localStorage.removeItem('fitness_user_id')
    }
  }
})
