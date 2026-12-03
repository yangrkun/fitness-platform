import { defineStore } from 'pinia'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('fitness_token') || '',
    username: localStorage.getItem('fitness_username') || ''
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token)
  },
  actions: {
    setAuth(token, username) {
      this.token = token
      this.username = username
      localStorage.setItem('fitness_token', token)
      localStorage.setItem('fitness_username', username)
    },
    logout() {
      this.token = ''
      this.username = ''
      localStorage.removeItem('fitness_token')
      localStorage.removeItem('fitness_username')
    }
  }
})
