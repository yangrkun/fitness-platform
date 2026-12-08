import http from './http'

export function fetchCaptcha() {
  return http.get('/captcha').then((res) => res.data.data)
}

export function register(payload) {
  return http.post('/user/register', payload).then((res) => res.data.data)
}

export function login(payload) {
  return http.post('/user/login', payload).then((res) => res.data.data)
}

export function listProjects() {
  return http.get('/fitness-project/list').then((res) => res.data.data)
}

export function createProject(payload) {
  // 创建项目时后端会同步调用 LLM 生成欢迎语，需放宽超时。
  return http
    .post('/fitness-project/create', payload, { timeout: 120000 })
    .then((res) => res.data.data)
}

export function getProject(projectId) {
  return http.get(`/fitness-project/${projectId}`).then((res) => res.data.data)
}

export function updateProject(projectId, payload) {
  return http.put(`/fitness-project/${projectId}`, payload).then((res) => res.data.data)
}

export function deleteProject(projectId) {
  return http.delete(`/fitness-project/${projectId}`).then((res) => res.data.data)
}

// 分页拉取：不传 beforeId 取最新一页，传 beforeId 继续往更早翻。
export function getChatHistory(projectId, { beforeId = null, limit = 50 } = {}) {
  const params = { project_id: projectId, limit }
  if (beforeId) {
    params.before_id = beforeId
  }
  return http.get('/chat/history', { params }).then((res) => res.data.data)
}

export function getLlmStats(days = 7) {
  return http.get('/llm/stats', { params: { days } }).then((res) => res.data.data)
}

export function sendChatMessage(payload) {
  return http
    .post('/chat/send', payload, { timeout: 180000 })
    .then((res) => res.data.data)
}

export function generatePlan(payload) {
  return http
    .post('/plan/generate', payload, { timeout: 240000 })
    .then((res) => res.data.data)
}

export function getCurrentPlan(projectId, weekStart = null) {
  const params = { project_id: projectId }
  if (weekStart) {
    params.week_start = weekStart
  }
  return http
    .get('/plan/current', { params })
    .then((res) => res.data.data)
}

export function getExercises() {
  return http.get('/plan/exercises').then((res) => res.data.data.items)
}

export function addCheckin(itemId) {
  return http
    .post('/plan/checkin', { item_id: itemId })
    .then((res) => res.data.data)
}

export function removeCheckin(itemId) {
  return http
    .delete('/plan/checkin', { params: { item_id: itemId } })
    .then((res) => res.data.data)
}
