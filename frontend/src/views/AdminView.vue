<script setup>
import { computed, onMounted, reactive, ref } from 'vue'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import {
  deleteAdminPost,
  getAdminPlans,
  getAdminPosts,
  getAdminStats,
  getAdminUsers,
  setAdminUserDisabled,
  unpublishAdminPlan
} from '../api'
import http from '../api/http'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const toast = useToast()

const menuItems = [
  { key: 'dashboard', label: '数据看板', desc: '用户、动态、方案、预约、评论与私信的实时概览' },
  { key: 'users', label: '用户管理', desc: '查看账号信息，禁用或解禁用户' },
  { key: 'posts', label: '动态管理', desc: '全站动态，可删除违规内容' },
  { key: 'plans', label: '方案管理', desc: '已公开方案，可下架' },
  { key: 'comments', label: '评论管理', desc: '全站评论，可删除违规内容' },
  { key: 'llm', label: '模型成本', desc: '按场景查看调用次数、token 与耗时' }
]

const active = ref('dashboard')
const forbidden = ref(false)
const stats = ref(null)
const statsLoading = ref(false)

const users = reactive({ items: [], total: 0, page: 1, pageSize: 20, keyword: '' })
const posts = reactive({ items: [], total: 0, page: 1, pageSize: 10 })
const plans = reactive({ items: [], total: 0, page: 1, pageSize: 10 })
const comments = reactive({ items: [], total: 0, page: 1, pageSize: 10 })
const llm = reactive({ summary: [], logs: [] })

const loadingUsers = ref(false)
const loadingPosts = ref(false)
const loadingPlans = ref(false)
const loadingComments = ref(false)
const loadingLlm = ref(false)

const confirmOpen = ref(false)
const confirmBusy = ref(false)
const pending = ref(null)

const section = computed(
  () => menuItems.find((item) => item.key === active.value) || menuItems[0]
)

const statCards = computed(() => {
  const data = stats.value
  const value = (key) => (data ? data[key] : '—')
  return [
    { label: '用户总数', value: value('user_count') },
    { label: '动态总数', value: value('post_count') },
    { label: '方案总数', value: value('plan_count') },
    { label: '预约总数', value: value('booking_count') },
    { label: '评论总数', value: value('comment_count') },
    { label: '私信总数', value: value('direct_message_count') },
    { label: '今日新增用户', value: value('today_new_user') },
    { label: '今日新增预约', value: value('today_new_booking') }
  ]
})

const confirmTitle = computed(() => {
  const item = pending.value
  if (!item) return '确认操作'
  if (item.kind === 'user') return item.item.disabled ? '解禁这个用户？' : '禁用这个用户？'
  if (item.kind === 'post') return '删除这条动态？'
  if (item.kind === 'comment') return '删除这条评论？'
  return '下架这个方案？'
})

const confirmMessage = computed(() => {
  const item = pending.value
  if (!item) return ''
  if (item.kind === 'user') {
    return item.item.disabled
      ? `解禁后「${item.item.username}」可以重新登录。`
      : `禁用后「${item.item.username}」将无法登录，已登录的会话不受影响。`
  }
  if (item.kind === 'post') {
    return '删除后，这条动态的点赞和评论会一并清除，且无法恢复。'
  }
  if (item.kind === 'comment') {
    return item.item.parent_id
      ? '删除后无法恢复，这条回复会被移除，其他评论保留。'
      : '删除后无法恢复，该评论下的回复会降级为普通评论。'
  }
  return '下架后方案广场不再显示，已复制过的用户不受影响。'
})

const confirmText = computed(() => {
  const item = pending.value
  if (!item) return '确认'
  if (item.kind === 'user') return item.item.disabled ? '解禁' : '禁用'
  if (item.kind === 'post' || item.kind === 'comment') return '删除'
  return '下架'
})

function handleError(error) {
  if (error.status === 403) {
    forbidden.value = true
    return
  }
  toast.error(error.message || '操作失败，请稍后重试')
}

async function loadStats() {
  statsLoading.value = true
  try {
    stats.value = await getAdminStats()
  } catch (error) {
    handleError(error)
  } finally {
    statsLoading.value = false
  }
}

async function loadUsers() {
  loadingUsers.value = true
  try {
    const data = await getAdminUsers({
      keyword: users.keyword,
      page: users.page,
      pageSize: users.pageSize
    })
    users.items = data.items
    users.total = data.total
  } catch (error) {
    handleError(error)
  } finally {
    loadingUsers.value = false
  }
}

async function loadPosts() {
  loadingPosts.value = true
  try {
    const data = await getAdminPosts({
      page: posts.page,
      pageSize: posts.pageSize
    })
    posts.items = data.items
    posts.total = data.total
  } catch (error) {
    handleError(error)
  } finally {
    loadingPosts.value = false
  }
}

async function loadPlans() {
  loadingPlans.value = true
  try {
    const data = await getAdminPlans({
      page: plans.page,
      pageSize: plans.pageSize
    })
    plans.items = data.items
    plans.total = data.total
  } catch (error) {
    handleError(error)
  } finally {
    loadingPlans.value = false
  }
}

async function fetchAdminComments() {
  const res = await http.get('/admin/comments', {
    params: { page: comments.page, page_size: comments.pageSize }
  })
  return res.data.data
}

async function removeAdminComment(commentId) {
  const res = await http.delete(`/admin/comments/${commentId}`)
  return res.data.data
}

async function fetchAdminLlm() {
  const res = await http.get('/admin/llm')
  return res.data.data
}

async function loadComments() {
  loadingComments.value = true
  try {
    const data = await fetchAdminComments()
    comments.items = data.items
    comments.total = data.total
  } catch (error) {
    handleError(error)
  } finally {
    loadingComments.value = false
  }
}

async function loadLlm() {
  loadingLlm.value = true
  try {
    const data = await fetchAdminLlm()
    llm.summary = data.summary
    llm.logs = data.logs
  } catch (error) {
    handleError(error)
  } finally {
    loadingLlm.value = false
  }
}

function switchTo(key) {
  if (active.value === key) return
  active.value = key
  if (key === 'dashboard') loadStats()
  if (key === 'users') loadUsers()
  if (key === 'posts') loadPosts()
  if (key === 'plans') loadPlans()
  if (key === 'comments') loadComments()
  if (key === 'llm') loadLlm()
}

function searchUsers() {
  users.page = 1
  loadUsers()
}

function pageCount(state) {
  return Math.max(1, Math.ceil(state.total / state.pageSize))
}

function goPage(kind, delta) {
  const state =
    kind === 'users'
      ? users
      : kind === 'posts'
        ? posts
        : kind === 'comments'
          ? comments
          : plans
  const next = state.page + delta
  if (next < 1 || next > pageCount(state)) return
  state.page = next
  if (kind === 'users') loadUsers()
  if (kind === 'posts') loadPosts()
  if (kind === 'plans') loadPlans()
  if (kind === 'comments') loadComments()
}

function askUser(user) {
  if (user.id === auth.userId) return
  pending.value = { kind: 'user', item: user }
  confirmOpen.value = true
}

function askDeletePost(post) {
  pending.value = { kind: 'post', item: post }
  confirmOpen.value = true
}

function askUnpublish(plan) {
  pending.value = { kind: 'plan', item: plan }
  confirmOpen.value = true
}

function askDeleteComment(comment) {
  pending.value = { kind: 'comment', item: comment }
  confirmOpen.value = true
}

function cancelConfirm() {
  if (!confirmBusy.value) {
    confirmOpen.value = false
    pending.value = null
  }
}

async function runConfirm() {
  const item = pending.value
  if (!item || confirmBusy.value) return
  confirmBusy.value = true
  try {
    if (item.kind === 'user') {
      const data = await setAdminUserDisabled(item.item.id, !item.item.disabled)
      item.item.disabled = data.disabled
      toast.success(data.disabled ? '已禁用' : '已解禁')
    } else if (item.kind === 'post') {
      await deleteAdminPost(item.item.id)
      toast.success('已删除')
      await Promise.all([loadPosts(), loadStats()])
    } else if (item.kind === 'comment') {
      await removeAdminComment(item.item.id)
      toast.success('已删除')
      await Promise.all([loadComments(), loadStats()])
    } else {
      await unpublishAdminPlan(item.item.id)
      toast.success('已下架')
      await Promise.all([loadPlans(), loadStats()])
    }
    confirmOpen.value = false
    pending.value = null
  } catch (error) {
    handleError(error)
  } finally {
    confirmBusy.value = false
  }
}

function imageCount(value) {
  try {
    const images = JSON.parse(value || '[]')
    return Array.isArray(images) ? images.length : 0
  } catch {
    return 0
  }
}

function shortTime(value) {
  return value ? value.slice(0, 16) : '—'
}

function priceText(value) {
  const price = Number(value) || 0
  return price > 0 ? `¥${price.toFixed(2)}` : '免费'
}

onMounted(loadStats)
</script>

<template>
  <div v-if="forbidden" class="admin-forbidden">
    <div class="forbidden-icon">🔒</div>
    <h1>无权限访问后台</h1>
    <p>当前账号不是管理员，或没有后台访问权限。</p>
    <router-link to="/" class="admin-btn primary">返回首页</router-link>
  </div>

  <div v-else class="admin-page">
    <aside class="admin-side">
      <div class="admin-brand">
        <span class="brand-mark">F</span>
        <div>
          <strong>燃动</strong>
          <small>管理后台</small>
        </div>
      </div>
      <nav class="admin-nav">
        <button
          v-for="item in menuItems"
          :key="item.key"
          type="button"
          :class="['nav-item', { active: active === item.key }]"
          @click="switchTo(item.key)"
        >
          {{ item.label }}
        </button>
      </nav>
      <router-link to="/" class="admin-exit">← 返回用户端</router-link>
    </aside>

    <main class="admin-main">
      <header class="admin-head">
        <h1>{{ section.label }}</h1>
        <p>{{ section.desc }}</p>
      </header>

      <section v-if="active === 'dashboard'" class="stat-grid">
        <article v-for="card in statCards" :key="card.label" class="stat-card">
          <span>{{ card.label }}</span>
          <strong>{{ statsLoading ? '—' : card.value }}</strong>
        </article>
      </section>

      <section v-else-if="active === 'users'" class="panel">
        <div class="panel-toolbar">
          <div class="search-box">
            <input
              v-model="users.keyword"
              type="text"
              maxlength="50"
              placeholder="搜索用户名或昵称，回车搜索"
              @keyup.enter="searchUsers"
            />
            <button class="admin-btn primary" type="button" @click="searchUsers">搜索</button>
          </div>
          <span class="panel-count">共 {{ users.total }} 个用户</span>
        </div>

        <div class="table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>用户名</th>
                <th>昵称</th>
                <th>项目数</th>
                <th>动态数</th>
                <th>注册时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loadingUsers">
                <td colspan="7" class="table-empty">加载中…</td>
              </tr>
              <tr v-else-if="!users.items.length">
                <td colspan="7" class="table-empty">没有匹配的用户</td>
              </tr>
              <tr v-for="user in users.items" :key="user.id">
                <td>{{ user.id }}</td>
                <td>
                  {{ user.username }}
                  <span v-if="user.is_admin" class="tag admin">管理员</span>
                  <span v-if="user.disabled" class="tag disabled">已禁用</span>
                </td>
                <td>{{ user.nickname }}</td>
                <td>{{ user.project_count }}</td>
                <td>{{ user.post_count }}</td>
                <td>{{ shortTime(user.create_time) }}</td>
                <td>
                  <span v-if="user.id === auth.userId" class="muted">当前账号</span>
                  <button
                    v-else
                    type="button"
                    :class="['admin-btn', 'small', user.disabled ? 'ghost' : 'danger']"
                    @click="askUser(user)"
                  >
                    {{ user.disabled ? '解禁' : '禁用' }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pager">
          <button
            class="admin-btn small"
            type="button"
            :disabled="users.page <= 1"
            @click="goPage('users', -1)"
          >
            上一页
          </button>
          <span>第 {{ users.page }} / {{ pageCount(users) }} 页 · 共 {{ users.total }} 条</span>
          <button
            class="admin-btn small"
            type="button"
            :disabled="users.page >= pageCount(users)"
            @click="goPage('users', 1)"
          >
            下一页
          </button>
        </div>
      </section>

      <section v-else-if="active === 'posts'" class="panel">
        <div class="panel-toolbar">
          <span class="panel-count">共 {{ posts.total }} 条动态</span>
        </div>

        <div class="table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>作者</th>
                <th>正文</th>
                <th>图片</th>
                <th>点赞</th>
                <th>评论</th>
                <th>发布时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loadingPosts">
                <td colspan="7" class="table-empty">加载中…</td>
              </tr>
              <tr v-else-if="!posts.items.length">
                <td colspan="7" class="table-empty">还没有动态</td>
              </tr>
              <tr v-for="post in posts.items" :key="post.id">
                <td>{{ post.nickname }}</td>
                <td class="content-cell">{{ post.content || '（无文字）' }}</td>
                <td>{{ imageCount(post.images_json) }}</td>
                <td>{{ post.like_count }}</td>
                <td>{{ post.comment_count }}</td>
                <td>{{ shortTime(post.create_time) }}</td>
                <td>
                  <button class="admin-btn small danger" type="button" @click="askDeletePost(post)">
                    删除
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pager">
          <button
            class="admin-btn small"
            type="button"
            :disabled="posts.page <= 1"
            @click="goPage('posts', -1)"
          >
            上一页
          </button>
          <span>第 {{ posts.page }} / {{ pageCount(posts) }} 页 · 共 {{ posts.total }} 条</span>
          <button
            class="admin-btn small"
            type="button"
            :disabled="posts.page >= pageCount(posts)"
            @click="goPage('posts', 1)"
          >
            下一页
          </button>
        </div>
      </section>

      <section v-else-if="active === 'plans'" class="panel">
        <div class="panel-toolbar">
          <span class="panel-count">共 {{ plans.total }} 个已公开方案</span>
        </div>

        <div class="table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>标题</th>
                <th>作者</th>
                <th>价格</th>
                <th>已复制次数</th>
                <th>发布时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loadingPlans">
                <td colspan="6" class="table-empty">加载中…</td>
              </tr>
              <tr v-else-if="!plans.items.length">
                <td colspan="6" class="table-empty">没有已公开的方案</td>
              </tr>
              <tr v-for="plan in plans.items" :key="plan.id">
                <td>
                  {{ plan.title }}
                  <span class="tag">{{ plan.is_original ? '原创' : '复制' }}</span>
                </td>
                <td>{{ plan.nickname }}</td>
                <td>{{ priceText(plan.price) }}</td>
                <td>{{ plan.copied_count }}</td>
                <td>{{ shortTime(plan.create_time || plan.created_at) }}</td>
                <td>
                  <button class="admin-btn small danger" type="button" @click="askUnpublish(plan)">
                    下架
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pager">
          <button
            class="admin-btn small"
            type="button"
            :disabled="plans.page <= 1"
            @click="goPage('plans', -1)"
          >
            上一页
          </button>
          <span>第 {{ plans.page }} / {{ pageCount(plans) }} 页 · 共 {{ plans.total }} 条</span>
          <button
            class="admin-btn small"
            type="button"
            :disabled="plans.page >= pageCount(plans)"
            @click="goPage('plans', 1)"
          >
            下一页
          </button>
        </div>
      </section>

      <section v-else-if="active === 'comments'" class="panel">
        <div class="panel-toolbar">
          <span class="panel-count">共 {{ comments.total }} 条评论</span>
        </div>

        <div class="table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>内容</th>
                <th>作者</th>
                <th>所属动态</th>
                <th>父评论</th>
                <th>时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loadingComments">
                <td colspan="6" class="table-empty">加载中…</td>
              </tr>
              <tr v-else-if="!comments.items.length">
                <td colspan="6" class="table-empty">还没有评论</td>
              </tr>
              <tr v-for="comment in comments.items" :key="comment.id">
                <td class="content-cell">{{ comment.content }}</td>
                <td>{{ comment.nickname }}</td>
                <td>#{{ comment.post_id }}</td>
                <td>
                  {{
                    comment.parent_id
                      ? `回复 ${comment.reply_to_nickname || '某条评论'}`
                      : '—'
                  }}
                </td>
                <td>{{ shortTime(comment.create_time) }}</td>
                <td>
                  <button
                    class="admin-btn small danger"
                    type="button"
                    @click="askDeleteComment(comment)"
                  >
                    删除
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="pager">
          <button
            class="admin-btn small"
            type="button"
            :disabled="comments.page <= 1"
            @click="goPage('comments', -1)"
          >
            上一页
          </button>
          <span>第 {{ comments.page }} / {{ pageCount(comments) }} 页 · 共 {{ comments.total }} 条</span>
          <button
            class="admin-btn small"
            type="button"
            :disabled="comments.page >= pageCount(comments)"
            @click="goPage('comments', 1)"
          >
            下一页
          </button>
        </div>
      </section>

      <section v-else class="llm-page">
        <div class="panel">
          <div class="panel-toolbar">
            <span class="panel-count">按场景聚合</span>
          </div>
          <div class="table-wrap">
            <table class="admin-table">
              <thead>
                <tr>
                  <th>场景</th>
                  <th>调用次数</th>
                  <th>总 token</th>
                  <th>平均耗时</th>
                  <th>失败次数</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="loadingLlm">
                  <td colspan="5" class="table-empty">加载中…</td>
                </tr>
                <tr v-else-if="!llm.summary.length">
                  <td colspan="5" class="table-empty">还没有调用记录</td>
                </tr>
                <tr v-for="row in llm.summary" :key="row.scene">
                  <td>{{ row.scene }}</td>
                  <td>{{ row.call_count }}</td>
                  <td>{{ row.total_tokens }}</td>
                  <td>{{ row.avg_duration_ms }} ms</td>
                  <td>{{ row.failed_count }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="panel">
          <div class="panel-toolbar">
            <span class="panel-count">最近 20 条调用明细</span>
          </div>
          <div class="table-wrap">
            <table class="admin-table">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>场景</th>
                  <th>模型</th>
                  <th>prompt</th>
                  <th>completion</th>
                  <th>耗时</th>
                  <th>是否成功</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="loadingLlm">
                  <td colspan="7" class="table-empty">加载中…</td>
                </tr>
                <tr v-else-if="!llm.logs.length">
                  <td colspan="7" class="table-empty">还没有调用记录</td>
                </tr>
                <tr v-for="log in llm.logs" :key="log.id">
                  <td>{{ shortTime(log.create_time) }}</td>
                  <td>{{ log.scene }}</td>
                  <td>{{ log.model }}</td>
                  <td>{{ log.prompt_tokens }}</td>
                  <td>{{ log.completion_tokens }}</td>
                  <td>{{ log.duration_ms }} ms</td>
                  <td>
                    <span :class="['tag', log.success ? 'admin' : 'disabled']">
                      {{ log.success ? '成功' : '失败' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>

    <ConfirmDialog
      :open="confirmOpen"
      :loading="confirmBusy"
      :title="confirmTitle"
      :message="confirmMessage"
      :confirm-text="confirmText"
      @confirm="runConfirm"
      @cancel="cancelConfirm"
    />
  </div>
</template>

<style scoped>
.admin-page {
  display: flex;
  min-height: 100vh;
  background: #f5f7f3;
  color: #1c2b22;
}

.admin-side {
  position: fixed;
  top: 0;
  bottom: 0;
  left: 0;
  display: flex;
  flex-direction: column;
  width: 200px;
  padding: 22px 14px;
  background: #0f3d2b;
  color: #ffffff;
}

.admin-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 8px 24px;
}

.brand-mark {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: #b8e986;
  color: #0c3d2a;
  font-size: 18px;
  font-weight: 900;
}

.admin-brand strong {
  display: block;
  font-size: 15px;
  font-weight: 800;
}

.admin-brand small {
  display: block;
  margin-top: 2px;
  color: rgba(255, 255, 255, 0.6);
  font-size: 11px;
}

.admin-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  padding: 11px 12px;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: rgba(255, 255, 255, 0.72);
  font-size: 13.5px;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
}

.nav-item:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
}

.nav-item.active {
  background: #b8e986;
  color: #0c3d2a;
}

.admin-exit {
  margin-top: auto;
  padding: 10px 12px;
  color: rgba(255, 255, 255, 0.68);
  font-size: 12px;
  text-decoration: none;
}

.admin-exit:hover {
  color: #ffffff;
}

.admin-main {
  flex: 1;
  min-width: 0;
  margin-left: 200px;
  padding: 34px 40px 56px;
}

.admin-head h1 {
  margin: 0;
  font-size: 26px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.admin-head p {
  margin: 8px 0 0;
  color: #6f7d73;
  font-size: 13.5px;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: 26px;
}

.stat-card {
  padding: 20px 22px;
  border: 1px solid #e3e9df;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 6px 18px rgba(19, 32, 25, 0.04);
}

.stat-card span {
  color: #6f7d73;
  font-size: 12.5px;
  font-weight: 700;
}

.stat-card strong {
  display: block;
  margin-top: 10px;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.panel {
  margin-top: 26px;
  padding: 20px;
  border: 1px solid #e3e9df;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 6px 18px rgba(19, 32, 25, 0.04);
}

.panel-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.search-box {
  display: flex;
  gap: 8px;
}

.search-box input {
  width: 300px;
  padding: 9px 13px;
  border: 1px solid #dce4d8;
  border-radius: 9px;
  background: #ffffff;
  font-size: 13px;
  outline: none;
}

.search-box input:focus {
  border-color: #17694a;
}

.panel-count {
  color: #6f7d73;
  font-size: 12.5px;
}

.table-wrap {
  overflow-x: auto;
  border: 1px solid #e7ece3;
  border-radius: 12px;
}

.admin-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

.admin-table th {
  padding: 11px 14px;
  border-bottom: 1px solid #e7ece3;
  background: #f7f9f5;
  color: #6f7d73;
  font-size: 12px;
  font-weight: 800;
  text-align: left;
  white-space: nowrap;
}

.admin-table td {
  padding: 13px 14px;
  border-bottom: 1px solid #f0f3ed;
  vertical-align: top;
}

.admin-table tbody tr:last-child td {
  border-bottom: none;
}

.content-cell {
  max-width: 420px;
  overflow: hidden;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-height: 1.55;
  word-break: break-word;
}

.table-empty {
  padding: 36px 14px !important;
  color: #8a978e;
  text-align: center;
}

.tag {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 7px;
  border-radius: 999px;
  background: #eef1ec;
  color: #6f7d73;
  font-size: 10.5px;
  font-weight: 700;
  vertical-align: middle;
}

.tag.admin {
  background: #e6f4d9;
  color: #17694a;
}

.tag.disabled {
  background: #fdecea;
  color: #c4473a;
}

.muted {
  color: #8a978e;
  font-size: 12.5px;
}

.admin-btn {
  padding: 8px 14px;
  border: 1px solid #dce4d8;
  border-radius: 9px;
  background: #ffffff;
  color: #33443a;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.admin-btn:disabled {
  opacity: 0.45;
  cursor: default;
}

.admin-btn.small {
  padding: 6px 11px;
  font-size: 12px;
}

.admin-btn.primary {
  border-color: #17694a;
  background: #17694a;
  color: #ffffff;
}

.admin-btn.danger {
  border-color: #efc9c4;
  background: #fff6f4;
  color: #c4473a;
}

.admin-btn.ghost {
  border-color: #cfe0d2;
  background: #f1f8ee;
  color: #17694a;
}

.pager {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 14px;
  margin-top: 16px;
  color: #6f7d73;
  font-size: 12.5px;
}

.admin-forbidden {
  display: grid;
  place-items: center;
  align-content: center;
  gap: 10px;
  min-height: 100vh;
  padding: 24px;
  background: #f5f7f3;
  text-align: center;
}

.forbidden-icon {
  font-size: 40px;
}

.admin-forbidden h1 {
  margin: 0;
  font-size: 26px;
  letter-spacing: -0.02em;
}

.admin-forbidden p {
  margin: 0 0 8px;
  color: #6f7d73;
  font-size: 13.5px;
}

@media (max-width: 900px) {
  .admin-page {
    display: block;
  }

  .admin-side {
    position: static;
    width: auto;
    padding: 14px 16px;
  }

  .admin-brand {
    padding-bottom: 12px;
  }

  .admin-nav {
    flex-direction: row;
    flex-wrap: wrap;
  }

  .admin-exit {
    display: none;
  }

  .admin-main {
    margin-left: 0;
    padding: 22px 16px 40px;
  }

  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .panel-toolbar {
    align-items: flex-start;
    flex-direction: column;
  }

  .search-box input {
    width: min(300px, 60vw);
  }
}
</style>
