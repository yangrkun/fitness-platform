<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'

import PageHeader from '../components/PageHeader.vue'
import UserAvatar from '../components/UserAvatar.vue'
import {
  getCurrentPlan,
  getMyProfile,
  getUnreadCount,
  listProjects
} from '../api'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()

const LAST_PROJECT_KEY = 'fitness_last_project_id'

const projects = ref([])
const profile = ref(null)
const loading = ref(true)
const weekDone = ref(0)
const weekTotal = ref(0)
const unreadCount = ref(0)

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
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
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
</style>