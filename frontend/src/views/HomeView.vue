<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import ProjectFormModal from '../components/ProjectFormModal.vue'
import UserAvatar from '../components/UserAvatar.vue'
import {
  createProject,
  getCurrentPlan,
  getMyProfile,
  getPostFeed,
  listProjects
} from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const LAST_PROJECT_KEY = 'fitness_last_project_id'
const WEEKDAY_SHORT = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

const projects = ref([])
const loading = ref(true)
const plan = ref(null)
const planLoading = ref(true)
const activeProjectId = ref(null)
const profile = ref(null)
const latestPosts = ref([])
const modalOpen = ref(false)
const creating = ref(false)

function localDateOnly(date = new Date()) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate())
}

function getMonday(date = new Date()) {
  const base = localDateOnly(date)
  const offset = (base.getDay() + 6) % 7
  base.setDate(base.getDate() - offset)
  return base
}

function formatDateOnly(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0')
  ].join('-')
}

const today = localDateOnly()
const weekStart = formatDateOnly(getMonday(today))
const todayIndex = (today.getDay() + 6) % 7

const RING_RADIUS = 34
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS
const QUICK_QUESTIONS = ['今天练什么', '动作怎么做才标准', '这周练得怎么样']

const username = computed(() => auth.username || '训练者')
const displayName = computed(() => profile.value?.nickname || username.value)
const userInitial = computed(() => displayName.value.slice(0, 1).toUpperCase())
const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 12) return '早上好'
  if (hour < 18) return '中午好'
  return '晚上好'
})
const todayLabel = computed(
  () => `${today.getMonth() + 1} 月 ${today.getDate()} 日 · ${WEEKDAY_SHORT[today.getDay()]}`
)

const activeProject = computed(
  () => projects.value.find((project) => project.id === activeProjectId.value) || null
)
const todayDay = computed(
  () => plan.value?.days.find((day) => day.day_index === todayIndex) || null
)
const todayItems = computed(() => todayDay.value?.items || [])
const todayStats = computed(() => {
  const items = todayItems.value
  const completed = items.filter((item) => item.completed).length
  return { completed, total: items.length, percent: items.length ? Math.round((completed / items.length) * 100) : 0 }
})
function truncateText(text, max = 8) {
  return text.length > max ? `${text.slice(0, max)}…` : text
}

const todayFocus = computed(() => {
  if (loading.value) return '正在加载今日安排…'
  if (!projects.value.length) return '先建一个训练项目'
  if (!plan.value) return '本周还没有训练计划'
  if (!todayDay.value) return '今天没有安排'
  if (todayDay.value.is_rest) return '休息日'
  return truncateText(todayDay.value.focus || '训练')
})

const todayProgress = computed(() => {
  if (!todayDay.value || todayDay.value.is_rest) return ''
  return `${todayStats.value.completed}/${todayStats.value.total}`
})

const todayPart = computed(
  () => todayDay.value?.focus || todayDay.value?.title || todayDay.value?.part || ''
)

const todayMinutes = computed(() => {
  const count = todayItems.value.length
  return count ? Math.round((count * 8) / 5) * 5 : 0
})

/** 与「我的」页一致：只统计当前项目本周非休息日的动作。 */
const weekStats = computed(() => {
  if (!plan.value) return { done: 0, total: 0, rate: 0, activeDays: 0 }
  let done = 0
  let total = 0
  let activeDays = 0
  for (const day of plan.value.days) {
    if (day.is_rest) continue
    let dayDone = false
    for (const item of day.items || []) {
      total += 1
      if (item.completed) {
        done += 1
        dayDone = true
      }
    }
    if (dayDone) activeDays += 1
  }
  return { done, total, rate: total ? done / total : 0, activeDays }
})

const weekSummary = computed(() => {
  const { done, total, activeDays } = weekStats.value
  if (!total) return '本周还没有安排'
  if (streakDays.value > 0) return `本周完成 ${done}/${total} 个动作 · 连续 ${streakDays.value} 天`
  return `本周完成 ${done}/${total} 个动作 · ${activeDays} 天有训练`
})

const weekRingOffset = computed(
  () => RING_CIRCUMFERENCE * (1 - weekStats.value.rate)
)

const suggestedPart = computed(() => {
  const day = todayDay.value
  if (day && !day.is_rest && (day.focus || day.title)) {
    return day.focus || day.title
  }
  const next =
    plan.value?.days.find(
      (item) => item.day_index >= todayIndex && !item.is_rest && item.items?.length
    ) ||
    plan.value?.days.find((item) => !item.is_rest && item.items?.length)
  return next?.focus || next?.title || '一次轻训练'
})

/** 连续天数：接口只给 completed 布尔值，按完成动作所在的计划日期回溯。 */
const streakDays = computed(() => {
  if (!plan.value?.week_start) return 0
  const trained = new Set()
  const start = new Date(`${plan.value.week_start}T00:00:00`)
  if (Number.isNaN(start.getTime())) return 0
  for (const day of plan.value.days) {
    if (day.is_rest) continue
    if (!(day.items || []).some((item) => item.completed)) continue
    const date = new Date(start)
    date.setDate(date.getDate() + day.day_index)
    trained.add(formatDateOnly(date))
  }
  let cursor = localDateOnly()
  if (!trained.has(formatDateOnly(cursor))) {
    cursor.setDate(cursor.getDate() - 1)
  }
  let count = 0
  while (trained.has(formatDateOnly(cursor))) {
    count += 1
    cursor.setDate(cursor.getDate() - 1)
  }
  return count
})

const coachBrief = computed(() => {
  if (!projects.value.length) return ''
  const day = todayDay.value
  if (day && !day.is_rest && (day.items?.length || 0) > 0) {
    return `今天练${todayPart.value || '训练'}，${day.items.length}个动作，预计${todayMinutes.value}分钟`
  }
  const { done, total } = weekStats.value
  if (total > 0 && done / total >= 0.8) {
    return `本周已完成 ${done}/${total} 个动作，节奏很好`
  }
  if (plan.value && done === 0 && today.getDay() !== 1) {
    return `本周还没开练，今天从${suggestedPart.value}开始`
  }
  if (!plan.value) return '还没有周计划，先定一个 8 周目标'
  if (day?.is_rest) return '今天是休息日，好好恢复，明天继续'
  return `本周已完成 ${done}/${total} 个动作，继续保持`
})

function askCoach(question) {
  if (!activeProject.value) return
  router.push({
    name: 'chat',
    params: { projectId: activeProject.value.id },
    query: { q: question }
  })
}

const gridItems = computed(() => {
  const items = [
    {
      key: 'my-plans',
      label: '我的方案',
      icon: '📋',
      to: { name: 'coach', query: { tab: 'mine' } }
    }
  ]
  if (projects.value.length) {
    items.unshift({
      key: 'create',
      label: '新建计划',
      icon: '➕',
      action: 'create'
    })
  }
  return items
})

function startToday() {
  if (activeProject.value) {
    router.push({ name: 'chat', params: { projectId: activeProject.value.id } })
  } else {
    openCreate()
  }
}

function openCreate() {
  modalOpen.value = true
}

function closeCreate() {
  if (!creating.value) modalOpen.value = false
}

async function handleCreate(payload) {
  if (creating.value) return
  creating.value = true
  try {
    const data = await createProject(payload)
    localStorage.setItem(LAST_PROJECT_KEY, String(data.project_id))
    modalOpen.value = false
    toast.success('项目已创建，开始和教练聊吧')
    await load()
    router.replace({ name: 'chat', params: { projectId: data.project_id } })
  } catch (error) {
    toast.error(error.message || '创建失败，请稍后重试')
  } finally {
    creating.value = false
  }
}

async function loadLatestPosts() {
  try {
    const data = await getPostFeed({ limit: 2 })
    latestPosts.value = data.items.slice(0, 2)
  } catch {
    // 最新动态是补充内容，失败就整块隐藏，不打扰用户
    latestPosts.value = []
  }
}

async function loadPlan(project) {
  if (!project) {
    plan.value = null
    planLoading.value = false
    return
  }
  planLoading.value = true
  try {
    plan.value = await getCurrentPlan(project.id, weekStart)
  } catch {
    plan.value = null
  } finally {
    planLoading.value = false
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
    const stored = Number(localStorage.getItem(LAST_PROJECT_KEY))
    const matched = projects.value.find((project) => project.id === stored)
    const chosen = matched || projects.value[0] || null
    activeProjectId.value = chosen ? chosen.id : null
    if (chosen) {
      localStorage.setItem(LAST_PROJECT_KEY, String(chosen.id))
    }
    await loadPlan(chosen)
  } catch (error) {
    toast.error(error.message || '加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function openProject(project) {
  localStorage.setItem(LAST_PROJECT_KEY, String(project.id))
  router.push({ name: 'chat', params: { projectId: project.id } })
}

onMounted(() => {
  load()
  loadLatestPosts()
})
</script>

<template>
  <div class="home-page">
    <header class="home-top">
      <div class="container home-top-inner">
        <div class="brand">
          <span class="brand-mark">F</span>
          <span>燃动 FitCoach</span>
        </div>
        <span class="avatar" :title="username">{{ userInitial }}</span>
      </div>
    </header>

    <main class="container">
      <section class="welcome-card">
        <div class="welcome-copy">
          <p class="welcome-date">{{ todayLabel }}</p>
          <h1>{{ greeting }}，{{ displayName }}</h1>
          <div class="welcome-today">
            <span class="welcome-focus">今天：{{ todayFocus }}</span>
            <span v-if="todayProgress" class="welcome-progress">{{ todayProgress }}</span>
          </div>
        </div>
        <button class="welcome-start" type="button" @click="startToday">
          开始
        </button>
      </section>

      <section v-if="projects.length" class="coach-brief">
        <span class="brief-tag">教练说</span>
        <p class="brief-text">{{ coachBrief }}</p>
        <button class="btn btn-ghost btn-sm brief-btn" type="button" @click="startToday">
          聊聊
        </button>
      </section>

      <router-link
        v-if="activeProject && plan"
        :to="{ name: 'plan', params: { projectId: activeProject.id } }"
        class="today-block"
      >
        <div class="today-block-head">
          <div>
            <p class="eyebrow">TODAY</p>
            <h2>今日训练</h2>
          </div>
          <div class="today-head-right">
            <span class="today-day-label">{{ todayDay?.day_label || '' }}</span>
            <span class="today-week-link">本周 →</span>
          </div>
        </div>

        <p v-if="!todayDay" class="today-rest">今天没有安排。</p>
        <p v-else-if="todayDay.is_rest" class="today-rest">
          今天是休息日，给身体留点恢复时间。
        </p>
        <template v-else>
          <div v-if="todayItems.length" class="today-metrics">
            <div class="today-metric">
              <strong>{{ todayItems.length }}</strong>
              <span>动作</span>
            </div>
            <div class="today-metric">
              <strong>{{ todayMinutes }}</strong>
              <span>预计分钟</span>
            </div>
          </div>
        </template>
      </router-link>

      <section v-if="activeProject && plan" class="week-card">
        <div class="week-ring">
          <svg viewBox="0 0 92 92" aria-hidden="true">
            <circle class="ring-track" cx="46" cy="46" r="34" />
            <circle
              class="ring-value"
              cx="46"
              cy="46"
              r="34"
              :stroke-dasharray="RING_CIRCUMFERENCE"
              :stroke-dashoffset="weekRingOffset"
            />
          </svg>
          <span class="ring-label">{{ weekStats.done }}/{{ weekStats.total }}</span>
        </div>
        <div class="week-copy">
          <p class="eyebrow">WEEK</p>
          <h2>本周进度</h2>
          <p>{{ weekSummary }}</p>
        </div>
      </section>

      <section v-if="activeProject" class="quick-ask">
        <div class="section-head">
          <h2>快捷问教练</h2>
        </div>
        <div class="quick-bubbles">
          <button
            v-for="question in QUICK_QUESTIONS"
            :key="question"
            class="quick-bubble"
            type="button"
            @click="askCoach(question)"
          >
            {{ question }}
          </button>
        </div>
      </section>

      <button
        v-if="!loading && !projects.length"
        class="create-hero"
        type="button"
        @click="openCreate"
      >
        <span class="create-hero-icon">＋</span>
        <span class="create-hero-copy">
          <strong>开始制定第一个计划</strong>
          <em>告诉教练你的目标，他会帮你排一周训练</em>
        </span>
        <span class="create-hero-arrow">→</span>
      </button>

      <section class="entry-grid">
        <template v-for="item in gridItems" :key="item.key">
          <button
            v-if="item.action === 'create'"
            class="entry-item"
            type="button"
            @click="openCreate"
          >
            <span class="entry-icon">{{ item.icon }}</span>
            <span class="entry-label">{{ item.label }}</span>
          </button>
          <router-link v-else :to="item.to" class="entry-item">
            <span class="entry-icon">{{ item.icon }}</span>
            <span class="entry-label">{{ item.label }}</span>
            <span v-if="item.badge > 0" class="entry-badge">
              {{ item.badge > 99 ? '99+' : item.badge }}
            </span>
          </router-link>
        </template>
      </section>

      <section v-if="projects.length" class="projects">
        <div class="section-head">
          <h2>我的项目</h2>
          <router-link :to="{ name: 'projects' }" class="section-more">全部 {{ projects.length }} 个</router-link>
        </div>
        <div class="project-scroll">
          <button
            v-for="project in projects.slice(0, 4)"
            :key="project.id"
            type="button"
            class="project-chip"
            @click="openProject(project)"
          >
            <span class="chip-goal">{{ project.goal }}</span>
            <strong>{{ project.project_name }}</strong>
            <em>独立对话记忆</em>
          </button>
        </div>
      </section>

      <section v-if="latestPosts.length" class="latest">
        <div class="section-head">
          <h2>最新动态</h2>
          <router-link :to="{ name: 'community' }" class="section-more">查看全部</router-link>
        </div>
        <div class="latest-list">
          <router-link
            v-for="post in latestPosts"
            :key="post.id"
            :to="{ name: 'post', params: { postId: post.id } }"
            class="latest-card"
          >
            <UserAvatar
              :name="post.author.nickname"
              :src="post.author.avatar"
              :size="34"
            />
            <div class="latest-body">
              <strong>{{ post.author.nickname }}</strong>
              <p>{{ post.content || '分享了图片' }}</p>
            </div>
            <img
              v-if="post.images && post.images.length"
              :src="post.images[0]"
              class="latest-thumb"
              alt=""
            />
          </router-link>
        </div>
      </section>
    </main>

    <ProjectFormModal
      :open="modalOpen"
      :project="null"
      :loading="creating"
      @close="closeCreate"
      @submit="handleCreate"
    />
  </div>
</template>

<style scoped>
.home-page {
  min-height: 100vh;
  padding-bottom: 24px;
}

.home-top {
  position: sticky;
  top: 0;
  z-index: 20;
  background: rgba(244, 246, 240, 0.86);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(224, 231, 220, 0.7);
}

.home-top-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 62px;
}

.hello {
  padding: 26px 0 18px;
}

.hello h1 {
  margin: 0;
  font-size: clamp(24px, 5vw, 34px);
  font-weight: 800;
  letter-spacing: -0.035em;
}

.card {
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.today-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.today-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.today-head h2 {
  margin: 0 0 6px;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.today-sub {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.today-more {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
}

.today-bar {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.bar-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  color: var(--ink-3);
  font-size: 12.5px;
}

.bar-head strong {
  color: var(--ink-2);
  font-weight: 800;
}

.bar-head span {
  color: var(--brand);
  font-weight: 800;
}

.bar {
  height: 7px;
  overflow: hidden;
  border-radius: 999px;
  background: #e8eee3;
}

.bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--brand), #54a877);
  transition: width 0.2s ease;
}

.bar-week {
  margin: 0;
  color: #758b85;
  font-size: 11px;
}

.today-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.today-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 13px;
  border: 1px solid #edf0e9;
  border-radius: 14px;
  background: var(--surface-soft);
}

.today-item.done {
  border-color: #dbe9cf;
  background: #f6faef;
}

.today-item input {
  width: 17px;
  height: 17px;
  margin: 2px 0 0;
  accent-color: var(--brand);
}

.today-item div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  flex: 1;
  min-width: 0;
}

.today-item strong {
  font-size: 13.5px;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.today-item span {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
}

.today-rest {
  margin: 0;
  padding: 16px;
  border-radius: 14px;
  background: #f0f2ed;
  color: #6f7b72;
  font-size: 13.5px;
}

.today-none p {
  margin: 0 0 12px;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.7;
}

.today-loading {
  display: grid;
  gap: 10px;
}

.quick {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.quick-item {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding: 15px 14px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.72);
  transition:
    transform 0.18s ease,
    border-color 0.18s ease;
}

.quick-item:hover {
  transform: translateY(-2px);
  border-color: var(--line-strong);
}

.quick-ic {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 10.5px;
  font-weight: 900;
  letter-spacing: 0.04em;
}

.quick-item strong {
  display: block;
  font-size: 13.5px;
  font-weight: 800;
}

.quick-item em {
  display: block;
  margin-top: 2px;
  color: var(--muted);
  font-size: 11.5px;
  font-style: normal;
  line-height: 1.5;
}

.welcome-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 22px;
  border-radius: 24px;
  background: linear-gradient(135deg, var(--brand), var(--brand-deep));
  color: #ffffff;
  box-shadow: 0 18px 40px rgba(12, 61, 42, 0.22);
}

.welcome-copy {
  min-width: 0;
}

.welcome-date {
  margin: 0 0 6px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.welcome-copy h1 {
  margin: 0;
  font-size: clamp(20px, 4.5vw, 26px);
  font-weight: 800;
  letter-spacing: -0.03em;
}

.welcome-today {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  margin-top: 8px;
}

.welcome-focus {
  min-width: 0;
  overflow: hidden;
  color: rgba(255, 255, 255, 0.82);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.welcome-progress {
  flex-shrink: 0;
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.18);
  color: #ffffff;
  font-size: 11px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.coach-brief {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
}

.brief-tag {
  flex-shrink: 0;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 10.5px;
  font-weight: 800;
}

.brief-text {
  flex: 1;
  min-width: 0;
  margin: 0;
  color: var(--ink-2);
  font-size: 12.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.brief-btn {
  flex-shrink: 0;
}

.today-block {
  display: block;
  margin-top: 14px;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
  color: inherit;
  text-decoration: none;
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.today-block:hover {
  border-color: var(--line-strong);
  transform: translateY(-1px);
}

.today-block-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.today-block-head .eyebrow {
  margin-bottom: 4px;
}

.today-block-head h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.today-head-right {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  gap: 8px;
}

.today-day-label {
  flex-shrink: 0;
  color: var(--muted);
  font-size: 11.5px;
}

.today-week-link {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 11px;
  font-weight: 700;
}

.today-focus {
  margin: 10px 0 0;
  color: var(--ink-2);
  font-size: 13.5px;
  font-weight: 800;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.today-part-label {
  display: inline-block;
  margin-right: 6px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 10px;
  font-weight: 800;
  vertical-align: 1px;
}

.today-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.today-metric {
  min-width: 0;
  padding: 10px;
  border: 1px solid #edf0e9;
  border-radius: 12px;
  background: var(--surface-soft);
  text-align: center;
}

.today-metric strong {
  display: block;
  font-size: 19px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.today-metric span {
  display: block;
  margin-top: 3px;
  color: var(--muted);
  font-size: 10.5px;
}

.today-rest {
  margin: 12px 0 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.week-card {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
  margin-top: 14px;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
}

.week-ring {
  position: relative;
  flex-shrink: 0;
  width: 92px;
  height: 92px;
}

.week-ring svg {
  display: block;
  width: 92px;
  height: 92px;
}

.ring-track {
  fill: none;
  stroke: var(--lime-soft);
  stroke-width: 6;
}

.ring-value {
  fill: none;
  stroke: var(--color-primary);
  stroke-width: 6;
  stroke-linecap: round;
  transform: rotate(-90deg);
  transform-origin: 46px 46px;
  transition: stroke-dashoffset 0.3s ease;
}

.ring-label {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--ink-2);
  font-size: 16px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.week-copy {
  flex: 1;
  min-width: 0;
}

.week-copy .eyebrow {
  margin-bottom: 4px;
}

.week-copy h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.week-copy p {
  margin: 6px 0 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.quick-ask {
  margin-top: 20px;
}

.quick-bubbles {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.quick-bubble {
  padding: 9px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 700;
  box-shadow: var(--shadow-card);
  cursor: pointer;
  transition: border-color 0.18s ease, color 0.18s ease;
}

.quick-bubble:hover {
  border-color: var(--brand);
  color: var(--brand);
}

.create-hero {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  margin-top: 14px;
  padding: 18px;
  border: none;
  border-radius: var(--radius-card);
  background: linear-gradient(135deg, var(--brand), var(--brand-deep));
  color: #ffffff;
  text-align: left;
  box-shadow: 0 14px 32px rgba(12, 61, 42, 0.18);
  transition: transform 0.16s ease, box-shadow 0.16s ease;
}

.create-hero:active {
  transform: scale(0.985);
  box-shadow: 0 8px 20px rgba(12, 61, 42, 0.16);
}

.create-hero-icon {
  display: grid;
  place-items: center;
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.18);
  font-size: 22px;
}

.create-hero-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.create-hero-copy strong {
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.create-hero-copy em {
  color: rgba(255, 255, 255, 0.78);
  font-size: 12.5px;
  font-style: normal;
  line-height: 1.5;
}

.create-hero-arrow {
  flex-shrink: 0;
  color: rgba(255, 255, 255, 0.8);
  font-size: 18px;
}

.welcome-start {
  flex-shrink: 0;
  padding: 10px 20px;
  border: none;
  border-radius: 999px;
  background: var(--lime);
  color: var(--brand-deep);
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
}

.entry-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.entry-item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 14px 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
  color: var(--color-text);
  text-decoration: none;
  cursor: pointer;
}

.entry-icon {
  font-size: 23px;
  line-height: 1;
}

.entry-label {
  font-size: 12px;
  font-weight: 800;
}

.entry-badge {
  position: absolute;
  top: 7px;
  right: 7px;
  display: grid;
  place-items: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--danger);
  color: #ffffff;
  font-size: 10px;
  font-weight: 800;
}

@container (max-width: 480px) {
  .create-hero-arrow {
    display: none;
  }
}

@media (max-width: 375px) {
  .entry-label {
    font-size: 11px;
  }
}

.projects {
  margin-top: 24px;
}

.section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 12px;
}

.section-head h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.section-more {
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
}

.project-scroll {
  display: flex;
  gap: 10px;
  margin: 0 -16px;
  padding: 2px 16px 4px;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
}

.project-scroll::-webkit-scrollbar {
  display: none;
}

.project-chip {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 168px;
  padding: 15px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
  text-align: left;
  scroll-snap-align: start;
}

.chip-goal {
  align-self: flex-start;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--lime-soft);
  color: var(--brand-deep);
  font-size: 10.5px;
  font-weight: 800;
}

.project-chip strong {
  font-size: 14px;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.project-chip em {
  color: var(--muted);
  font-size: 11px;
  font-style: normal;
}

.latest {
  margin-top: 24px;
}

.latest-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.latest-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
  color: inherit;
  text-decoration: none;
}

.latest-body {
  flex: 1;
  min-width: 0;
}

.latest-body strong {
  display: block;
  overflow: hidden;
  color: var(--color-text);
  font-size: 12.5px;
  font-weight: 800;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.latest-body p {
  margin: 3px 0 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.latest-thumb {
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border-radius: 10px;
  object-fit: cover;
}

.empty-card {
  text-align: left;
}

.empty-card h2 {
  margin: 0 0 8px;
  font-size: 21px;
  letter-spacing: -0.02em;
}

.empty-card p:not(.eyebrow) {
  margin: 0 0 18px;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.75;
}

.skeleton.line {
  height: 13px;
  border-radius: 999px;
}

.skeleton.line.w40 {
  width: 40%;
}

.skeleton.line.w70 {
  width: 70%;
}

@container (max-width: 480px) {
  .quick {
    grid-template-columns: 1fr;
  }

  .quick-item {
    flex-direction: row;
    align-items: center;
    gap: 12px;
  }

  .quick-item em {
    margin-top: 1px;
  }
}
</style>