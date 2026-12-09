import axios from 'axios'

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('fitness_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    const body = response.data
    if (body && typeof body.code === 'number' && body.code !== 200) {
      return Promise.reject(new Error(body.msg || '请求失败'))
    }
    return response
  },
  (error) => {
    const status = error.response?.status
    const message =
      error.response?.data?.msg ||
      (error.code === 'ECONNABORTED' ? '请求超时，请稍后重试' : '网络异常，请稍后重试')

    if (status === 401) {
      localStorage.removeItem('fitness_token')
      localStorage.removeItem('fitness_username')
      localStorage.removeItem('fitness_user_id')
      const { pathname, search, hash } = window.location
      if (!pathname.startsWith('/login')) {
        // 带上来源地址，重新登录后能回到原来的页面，而不是一律回首页
        const redirect = encodeURIComponent(`${pathname}${search}${hash}`)
        window.location.href = `/login?redirect=${redirect}`
      }
    }

    const normalized = new Error(message)
    normalized.status = status
    normalized.code = error.response?.data?.code
    return Promise.reject(normalized)
  }
)

export default http
