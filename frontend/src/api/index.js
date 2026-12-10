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

export function sendSmsCode(phone) {
  return http.post('/user/send-code', { phone }).then((res) => res.data.data)
}

export function loginByCode(payload) {
  return http.post('/user/login-by-code', payload).then((res) => res.data.data)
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

/* ---------------- 方案市场 ---------------- */

export function getPlanMarket({ beforeId = null, limit = 20 } = {}) {
  const params = { limit }
  if (beforeId) params.before_id = beforeId
  return http.get('/plan/market', { params }).then((res) => res.data.data)
}

export function getPlanMarketDetail(planId) {
  return http.get(`/plan/market/${planId}`).then((res) => res.data.data)
}

export function getMyPlans() {
  return http.get('/plan/mine').then((res) => res.data.data)
}

export function publishPlan(planId, payload) {
  return http.post(`/plan/${planId}/publish`, payload).then((res) => res.data.data)
}

export function copyPlan(planId, payload) {
  return http.post(`/plan/${planId}/copy`, payload).then((res) => res.data.data)
}

/* ---------------- 社区动态 ---------------- */

export function getPostFeed({ userId = null, beforeId = null, limit = 20 } = {}) {
  const params = { limit }
  if (userId) params.user_id = userId
  if (beforeId) params.before_id = beforeId
  return http.get('/post/list', { params }).then((res) => res.data.data)
}

export function getPostDetail(postId) {
  return http.get(`/post/detail/${postId}`).then((res) => res.data.data)
}

export function createPost(payload) {
  return http.post('/post/create', payload).then((res) => res.data.data)
}

export function deletePost(postId) {
  return http.delete(`/post/${postId}`).then((res) => res.data.data)
}

export function likePost(postId) {
  return http.post('/post/like', { post_id: postId }).then((res) => res.data.data)
}

export function unlikePost(postId) {
  return http
    .delete('/post/like', { params: { post_id: postId } })
    .then((res) => res.data.data)
}

export function getPostComments(postId, { beforeId = null, limit = 50 } = {}) {
  const params = { post_id: postId, limit }
  if (beforeId) params.before_id = beforeId
  return http.get('/post/comment/list', { params }).then((res) => res.data.data)
}

export function addPostComment(postId, content, parentId = 0) {
  const body = { post_id: postId, content }
  if (parentId) body.parent_id = parentId
  return http.post('/post/comment', body).then((res) => res.data.data)
}

export function deletePostComment(commentId) {
  return http.delete(`/post/comment/${commentId}`).then((res) => res.data.data)
}

export function uploadImage(file) {
  const form = new FormData()
  form.append('file', file)
  return http
    .post('/upload/image', form, { timeout: 60000 })
    .then((res) => res.data.data)
}

/* ---------------- 个人主页 ---------------- */

export function getMyProfile() {
  return http.get('/user/profile').then((res) => res.data.data)
}

export function updateMyProfile(payload) {
  return http.put('/user/profile', payload).then((res) => res.data.data)
}

export function getUserProfile(userId) {
  return http.get(`/user/${userId}/profile`).then((res) => res.data.data)
}

export function updateUsername(username, password) {
  return http.put('/user/username', { username, password }).then((res) => res.data.data)
}

/* ---------------- 关注 ---------------- */

export function followUser(userId) {
  return http.post(`/follow/${userId}`).then((res) => res.data.data)
}

export function unfollowUser(userId) {
  return http.delete(`/follow/${userId}`).then((res) => res.data.data)
}

/* ---------------- 私信 ---------------- */

export function getMessageConversations() {
  return http.get('/message/conversations').then((res) => res.data.data)
}

export function getMessagesWith(
  userId,
  { beforeId = null, afterId = null, limit = 20 } = {}
) {
  const params = { limit }
  if (beforeId) params.before_id = beforeId
  if (afterId) params.after_id = afterId
  return http
    .get(`/message/with/${userId}`, { params })
    .then((res) => res.data.data)
}

export function sendDirectMessage(payload) {
  return http.post('/message/send', payload).then((res) => res.data.data)
}

export function readDirectMessages(userId) {
  return http.post(`/message/read/${userId}`).then((res) => res.data.data)
}

export function getUnreadCount() {
  return http.get('/message/unread-count').then((res) => res.data.data)
}

/* ---------------- 场馆预约 ---------------- */

export function createBooking(payload) {
  return http.post('/booking', payload).then((res) => res.data.data)
}

export function getMyBookings({ beforeId = null, limit = 20 } = {}) {
  const params = { limit }
  if (beforeId) params.before_id = beforeId
  return http.get('/booking/mine', { params }).then((res) => res.data.data)
}

export function cancelBooking(bookingId) {
  return http
    .post(`/booking/${bookingId}/cancel`)
    .then((res) => res.data.data)
}

/* ---------------- 管理后台 ---------------- */

export function getAdminStats() {
  return http.get('/admin/stats').then((res) => res.data.data)
}

export function getAdminUsers({ keyword = '', page = 1, pageSize = 20 } = {}) {
  return http
    .get('/admin/users', { params: { keyword, page, page_size: pageSize } })
    .then((res) => res.data.data)
}

export function setAdminUserDisabled(userId, disabled) {
  return http
    .post(`/admin/users/${userId}/disable`, { disabled })
    .then((res) => res.data.data)
}

export function getAdminPosts({ page = 1, pageSize = 10 } = {}) {
  return http
    .get('/admin/posts', { params: { page, page_size: pageSize } })
    .then((res) => res.data.data)
}

export function deleteAdminPost(postId) {
  return http.delete(`/admin/posts/${postId}`).then((res) => res.data.data)
}

export function getAdminPlans({ page = 1, pageSize = 10 } = {}) {
  return http
    .get('/admin/plans', { params: { page, page_size: pageSize } })
    .then((res) => res.data.data)
}

export function unpublishAdminPlan(planId) {
  return http
    .post(`/admin/plans/${planId}/unpublish`)
    .then((res) => res.data.data)
}
