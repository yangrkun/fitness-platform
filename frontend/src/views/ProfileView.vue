<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'

import PageHeader from '../components/PageHeader.vue'
import UserAvatar from '../components/UserAvatar.vue'
import {
  getCurrentPlan,
  getMyProfile,
  getUnreadCount,
  listProjects,
  updateUsername
} from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const toast = useToast()

const LAST_PROJECT_KEY = 'fitness_last_project_id'

const projects = ref([])
const profile = ref(null)
const loading = ref(true)
const weekDone = ref(0)
const weekTotal = ref(0)
const unreadCount = ref(0)

// 改 ID 弹窗
const idOpen = ref(false)
const idSaving = ref(false)
const idError = ref('')
const idForm = reactive({ username: '', password: '' })

function getMonday(date = new Date()) {
  const base = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  base.setDate(base.getDate() - ((base.getDay() + 6) % 7))
  return base
}

function formatDateOnly(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0')
  ].join('-')
}

const weekStart = formatDateOnly(getMonday())

const username = computed(() => profile.value?.nickname || auth.username || '训练者')
const avatar = computed(() => profile.value?.avatar || '')
const profileLink = computed(() =>
  profile.value
    ? { name: 'user', params: { userId: profile.value.id } }
    : { name: 'profile' }
)
const postCount = computed(() => profile.value?.post_count ?? 0)
const currentId = computed(() => profile.value?.username || auth.username || '')

function openIdModal() {
  // 老账号（demo / kai / u327381 这种）不是 10 位数字，不预填，让用户自己输新的
  idForm.username = /^\d{10}$/.test(currentId.value) ? currentId.value : ''
  idForm.password = ''
  idError.value = ''
  idOpen.value = true
}

function closeIdModal() {
  if (!idSaving.value) idOpen.value = false
}

async function saveId() {
  const value = idForm.username.trim()
  if (!/^\d{10}$/.test(value)) {
    idError.value = 'ID 必须是 10 位数字'
    return
  }
  if (!idForm.password) {
    idError.value = '请输入登录密码'
    return
  }
  if (value === currentId.value) {
    idError.value = '这已经是当前 ID 了'
    return
  }
  idSaving.value = true
  idError.value = ''
  try {
    const data = await updateUsername(value, idForm.password)
    auth.setUsername(data.username)
    if (profile.value) profile.value = { ...profile.value, username: data.username }
    idOpen.value = false
    toast.success('ID 已更新')
  } catch (error) {
    idError.value = error.message || '保存失败，请稍后重试'
  } finally {
    idSaving.value = false
  }
}

async function load() {
  loading.value = true
  try {
    const [projectList, me] = await Promise.all([
      listProjects(),
      getMyProfile().catch(() => null)
    ])
    projects.value = projectList
    profile.value = me
    if (me) auth.setAdmin(Boolean(me.is_admin))
    // 只统计「当前项目」，与首页今日卡片保持一致，避免两个页面报出不同的本周数字。
    const stored = Number(localStorage.getItem(LAST_PROJECT_KEY))
    const active = projects.value.find((project) => project.id === stored) || projects.value[0] || null
    const plan = active ? await getCurrentPlan(active.id, weekStart).catch(() => null) : null
    let done = 0
    let total = 0
    if (plan) {
      plan.days
        .filter((day) => !day.is_rest)
        .flatMap((day) => day.items)
        .forEach((item) => {
          total += 1
          if (item.completed) done += 1
        })
    }
    weekDone.value = done
    weekTotal.value = total
  } catch {
    projects.value = []
  } finally {
    loading.value = false
  }
}

async function loadUnread() {
  try {
    const data = await getUnreadCount()
    unreadCount.value = data.unread_count
  } catch {
    // 未读角标是辅助信息，失败时静默保留旧值
  }
}

function handleVisibility() {
  if (document.visibilityState === 'visible') {
    loadUnread()
  }
}

function logout() {
  auth.logout()
  localStorage.removeItem(LAST_PROJECT_KEY)
  window.location.href = '/login'
}

onMounted(() => {
  load()
  loadUnread()
  document.addEventListener('visibilitychange', handleVisibility)
})

onUnmounted(() => {
  document.removeEventListener('visibilitychange', handleVisibility)
})
</script>

<template>
  <div class="profile-page">
    <PageHeader title="我的" eyebrow="ME" />

    <main class="container">
      <section class="id-card-wrap">
        <router-link :to="profileLink" class="id-card">
          <UserAvatar :name="username" :src="avatar" :size="56" square />
          <div class="id-text">
            <h2>{{ username }}</h2>
            <p>已加入 {{ projects.length }} 个训练项目 · 发布 {{ postCount }} 条动态</p>
          </div>
          <span class="arrow">›</span>
        </router-link>
      </section>

      <section class="stats">
        <div class="stat">
          <strong>{{ projects.length }}</strong>
          <span>训练项目</span>
        </div>
        <div class="stat">
          <strong>{{ loading ? '—' : `${weekDone}/${weekTotal}` }}</strong>
          <span>本周完成</span>
        </div>
        <div class="stat">
          <strong>{{ postCount }}</strong>
          <span>发布动态</span>
        </div>
      </section>

      <section class="menu">
        <router-link v-if="profile?.is_admin" :to="{ name: 'admin' }" class="menu-item">
          <span>管理后台</span>
          <span class="arrow">›</span>
        </router-link>
        <router-link :to="profileLink" class="menu-item">
          <span>我的主页</span>
          <span class="arrow">›</span>
        </router-link>
        <router-link :to="{ name: 'messages' }" class="menu-item">
          <span class="menu-label">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v8A2.5 2.5 0 0 1 17.5 17H10l-4.2 3v-3H6.5A2.5 2.5 0 0 1 4 14.5v-8Z"
                stroke="currentColor"
                stroke-width="1.7"
                stroke-linejoin="round"
              />
              <path d="M8.4 9.2h7.2M8.4 12.4h4.6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
            </svg>
            消息
          </span>
          <span class="menu-right">
            <span v-if="unreadCount > 0" class="unread-badge">
              {{ unreadCount > 99 ? '99+' : unreadCount }}
            </span>
            <span class="arrow">›</span>
          </span>
        </router-link>
        <router-link :to="{ name: 'booking' }" class="menu-item">
          <span>我的预约</span>
          <span class="arrow">›</span>
        </router-link>
        <router-link :to="{ name: 'projects' }" class="menu-item">
          <span>我的项目</span>
          <span class="arrow">›</span>
        </router-link>
        <button class="menu-item" type="button" @click="openIdModal">
          <span>我的 ID</span>
          <span class="menu-right">
            <span class="muted">{{ currentId }}</span>
            <span class="arrow">›</span>
          </span>
        </button>
        <router-link :to="{ name: 'community' }" class="menu-item">
          <span>社区与我的发布</span>
          <span class="arrow">›</span>
        </router-link>
        <router-link :to="{ name: 'legal', params: { doc: 'privacy' } }" class="menu-item">
          <span>隐私政策</span>
          <span class="arrow">›</span>
        </router-link>
        <router-link :to="{ name: 'legal', params: { doc: 'terms' } }" class="menu-item">
          <span>用户协议</span>
          <span class="arrow">›</span>
        </router-link>
      </section>

      <section class="menu">
        <div class="menu-item static">
          <span>版本</span>
          <span class="muted">1.0.0 · 演示环境</span>
        </div>
      </section>

      <button class="logout" type="button" @click="logout">退出登录</button>
    </main>

    <div v-if="idOpen" class="modal-backdrop" @click.self="closeIdModal">
      <section class="id-modal" role="dialog" aria-modal="true" aria-labelledby="id-title">
        <p class="eyebrow">MY ID</p>
        <h2 id="id-title">修改我的 ID</h2>
        <p class="id-hint">10 位数字，可以反复改，但不能和别人重复。改完用新 ID 也能登录。</p>

        <label class="id-field">
          <span>新的 ID</span>
          <input
            v-model="idForm.username"
            class="input"
            type="text"
            inputmode="numeric"
            maxlength="10"
            placeholder="例：2026121038"
            @input="idForm.username = idForm.username.replace(/\D/g, '')"
            @keyup.enter="saveId"
          />
        </label>

        <label class="id-field">
          <span>登录密码</span>
          <input
            v-model="idForm.password"
            class="input"
            type="password"
            maxlength="128"
            placeholder="确认是你本人操作"
            autocomplete="current-password"
            @keyup.enter="saveId"
          />
        </label>

        <p v-if="idError" class="id-error">{{ idError }}</p>

        <div class="id-actions">
          <button class="btn btn-ghost" type="button" :disabled="idSaving" @click="closeIdModal">
            取消
          </button>
          <button class="btn btn-primary" type="button" :disabled="idSaving" @click="saveId">
            <span v-if="idSaving" class="spinner" />
            {{ idSaving ? '保存中…' : '保存' }}
          </button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.profile-page {
  min-height: 100vh;
  padding-bottom: 24px;
}

.profile-top {
  padding: 26px 0 14px;
}

.profile-top h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.035em;
}

.id-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
  color: inherit;
  transition:
    border-color 0.18s ease,
    transform 0.18s ease;
}

.id-card:active {
  transform: scale(0.995);
}

.id-card .arrow {
  margin-left: auto;
  color: #a8b5ab;
  font-size: 20px;
  line-height: 1;
}

.big-avatar {
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  flex-shrink: 0;
  border-radius: 18px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 22px;
  font-weight: 900;
}

.id-text h2 {
  margin: 0 0 4px;
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.id-text p {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.stat {
  padding: 14px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: rgba(255, 255, 255, 0.72);
  text-align: center;
}

.stat strong {
  display: block;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.stat span {
  display: block;
  margin-top: 4px;
  color: var(--muted);
  font-size: 11px;
}

.menu {
  margin-top: 12px;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
}

.menu-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 15px 16px;
  font-size: 14px;
  font-weight: 700;
  border-bottom: 1px solid #f1f4ee;
}

.menu-item:last-child {
  border-bottom: none;
}

.menu-item:active {
  background: var(--surface-soft);
}

.menu-item .arrow {
  color: #a8b5ab;
  font-size: 18px;
  line-height: 1;
}

.menu-label {
  display: flex;
  align-items: center;
  gap: 8px;
}

.menu-label svg {
  width: 18px;
  height: 18px;
  color: var(--brand);
}

.menu-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.unread-badge {
  display: grid;
  place-items: center;
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  border-radius: 999px;
  background: #e4574a;
  color: #ffffff;
  font-size: 11px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.menu-item.static {
  cursor: default;
}

.menu-item .muted {
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

/* 版本行这类只读信息保持轻量，不跟着 ID 值变粗 */
.menu-item.static .muted {
  color: var(--muted);
  font-size: 12px;
  font-weight: 500;
  letter-spacing: 0;
}

.logout {
  width: 100%;
  margin-top: 16px;
  padding: 14px;
  border: 1px solid rgba(196, 71, 58, 0.22);
  border-radius: 16px;
  background: #ffffff;
  color: var(--danger);
  font-size: 14px;
  font-weight: 800;
}

.menu-item[type='button'] {
  width: 100%;
  background: transparent;
  border: none;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
}

/* 按钮形态的菜单行：去掉点击后残留的浏览器黑色焦点环，键盘操作仍保留可访问样式 */
.menu-item[type='button']:focus {
  outline: none;
}

.menu-item[type='button']:focus-visible {
  outline: none;
  background: rgba(23, 105, 74, 0.05);
  border-radius: 14px;
}

.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(18, 28, 22, 0.45);
  animation: backdrop-in 0.18s ease both;
}

.id-modal {
  width: min(400px, 100%);
  padding: 22px;
  border-radius: 22px;
  background: #ffffff;
  box-shadow: 0 24px 60px rgba(16, 40, 28, 0.28);
  animation: modal-in 0.22s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.id-modal h2 {
  margin: 0;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.id-hint {
  margin: 6px 0 16px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.id-field {
  display: grid;
  gap: 6px;
  margin-bottom: 14px;
}

.id-field span {
  color: var(--ink-3);
  font-size: 12.5px;
  font-weight: 700;
}

.id-field .input {
  width: 100%;
  letter-spacing: 0.06em;
}

.id-error {
  margin: 0 0 12px;
  color: var(--danger);
  font-size: 12.5px;
  line-height: 1.6;
}

.id-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

@keyframes backdrop-in {
  from {
    opacity: 0;
  }
}

@keyframes modal-in {
  from {
    opacity: 0;
    transform: translateY(12px) scale(0.98);
  }
}
</style>