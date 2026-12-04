<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import ProjectFormModal from '../components/ProjectFormModal.vue'
import {
  addCheckin,
  createProject,
  deleteProject,
  generatePlan,
  getCurrentPlan,
  getProject,
  listProjects,
  removeCheckin,
  updateProject
} from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const LAST_PROJECT_KEY = 'fitness_last_project_id'
const WEEKDAY_LABELS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const projects = ref([])
const loading = ref(true)

const selectedProjectId = ref(null)
const todayPlan = ref(null)
const latestPlan = ref(null)
const todayLoading = ref(true)
const todayGenerating = ref(false)
const todayPendingIds = ref(new Set())

const modalOpen = ref(false)
const editingProject = ref(null)
const submitting = ref(false)

const confirmOpen = ref(false)
const deletingProject = ref(null)
const deleting = ref(false)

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

function formatMonthDay(date) {
  return `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
}

function parseDateOnly(value) {
  const [year, month, day] = String(value).split('-').map(Number)
  return new Date(year, month - 1, day)
}

const today = localDateOnly()
const currentWeekStartDate = getMonday(today)
const currentWeekStart = formatDateOnly(currentWeekStartDate)
const todayIndex = (today.getDay() + 6) % 7
const currentWeekDates = Array.from({ length: 7 }, (_, index) => {
  return new Date(
    currentWeekStartDate.getFullYear(),
    currentWeekStartDate.getMonth(),
    currentWeekStartDate.getDate() + index
  )
})

const username = computed(() => auth.username || '训练者')
const userInitial = computed(() => username.value.slice(0, 1).toUpperCase())

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '早上好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const selectedProject = computed(
  () => projects.value.find((project) => project.id === selectedProjectId.value) || null
)
const todayDay = computed(
  () => todayPlan.value?.days.find((day) => day.day_index === todayIndex) || null
)
const todayState = computed(() => {
  if (todayPlan.value) return 'current'
  if (!latestPlan.value) return 'none'
  if (latestPlan.value.week_start < currentWeekStart) return 'expired'
  if (latestPlan.value.week_start > currentWeekStart) return 'future'
  return 'none'
})
const todayNoPlanMessage = computed(() => {
  if (todayState.value === 'expired') {
    return '上周计划已结束，本周还没有训练计划'
  }
  if (todayState.value === 'future' && latestPlan.value) {
    const date = parseDateOnly(latestPlan.value.week_start)
    return `本周还没有训练计划，已有 ${formatMonthDay(date)} 那周的计划`
  }
  return '本周还没有训练计划'
})
const todayStats = computed(() => {
  const items = todayDay.value?.items || []
  const completed = items.filter((item) => item.completed).length
  const total = items.length
  return {
    completed,
    total,
    rate: total ? completed / total : 0
  }
})
const todayPercent = computed(() => Math.round(todayStats.value.rate * 100))
const todayPlanProgress = computed(() => {
  if (!todayPlan.value) return { completed: 0, total: 0, rate: 0 }
  const progress = todayPlan.value.progress
  if (
    progress &&
    Number.isFinite(progress.completed) &&
    Number.isFinite(progress.total)
  ) {
    return progress
  }
  const items = todayPlan.value.days
    .filter((day) => !day.is_rest)
    .flatMap((day) => day.items)
  const completed = items.filter((item) => item.completed).length
  const total = items.length
  return {
    completed,
    total,
    rate: total ? Number((completed / total).toFixed(2)) : 0
  }
})
const todayPlanPercent = computed(() =>
  Math.round((todayPlanProgress.value.rate || 0) * 100)
)
const weekCells = computed(() => {
  const days = todayPlan.value?.days || []
  return currentWeekDates.map((date, index) => {
    const day = days.find((item) => item.day_index === index)
    const items = day?.items || []
    const completed = items.filter((item) => item.completed).length
    const total = items.length
    return {
      key: formatDateOnly(date),
      label: WEEKDAY_LABELS[index],
      date: formatMonthDay(date),
      focus: day ? (day.focus || '').slice(0, 4) || '—' : '—',
      done: day ? (day.is_rest ? '休息' : `${completed}/${total}`) : '—',
      isToday: index === todayIndex,
      completed,
      total
    }
  })
})
const fullPlanLink = computed(() => {
  if (!selectedProject.value) return null
  return {
    name: 'plan',
    params: { projectId: selectedProject.value.id },
    query: { week_start: currentWeekStart }
  }
})
const futurePlanLink = computed(() => {
  if (!selectedProject.value || todayState.value !== 'future' || !latestPlan.value) {
    return null
  }
  return {
    name: 'plan',
    params: { projectId: selectedProject.value.id },
    query: { week_start: latestPlan.value.week_start }
  }
})
const futurePlanLabel = computed(() => {
  if (!latestPlan.value) return '查看那周计划'
  return `查看 ${formatMonthDay(parseDateOnly(latestPlan.value.week_start))} 那周计划`
})

function rememberProject(project) {
  if (project) {
    localStorage.setItem(LAST_PROJECT_KEY, String(project.id))
  }
}

function rememberSelectedProject() {
  rememberProject(selectedProject.value)
}

async function resolveInitialProject() {
  const stored = localStorage.getItem(LAST_PROJECT_KEY)
  const matched = projects.value.find((project) => String(project.id) === stored)
  if (matched) {
    selectedProjectId.value = matched.id
    return
  }

  selectedProjectId.value = null
  let chosen = null
  for (const project of projects.value.slice(0, 3)) {
    try {
      const plan = await getCurrentPlan(project.id, currentWeekStart)
      if (plan) {
        chosen = project
        break
      }
    } catch {
      // 单个项目查询失败不阻断默认选择，继续看下一个候选项。
    }
  }
  chosen = chosen || projects.value[0] || null
  selectedProjectId.value = chosen ? chosen.id : null
  if (chosen) {
    localStorage.setItem(LAST_PROJECT_KEY, String(chosen.id))
  } else {
    localStorage.removeItem(LAST_PROJECT_KEY)
  }
}

function onProjectChange(event) {
  const projectId = Number(event.target.value)
  if (!Number.isInteger(projectId) || projectId <= 0) return
  selectedProjectId.value = projectId
  localStorage.setItem(LAST_PROJECT_KEY, String(projectId))
  loadTodayPlan()
}

async function loadTodayPlan() {
  const project = selectedProject.value
  todayPlan.value = null
  latestPlan.value = null
  if (!project) {
    todayLoading.value = false
    return
  }

  todayLoading.value = true
  try {
    const [current, latest] = await Promise.all([
      getCurrentPlan(project.id, currentWeekStart),
      getCurrentPlan(project.id)
    ])
    if (selectedProjectId.value !== project.id) return
    todayPlan.value = current
    latestPlan.value = latest
  } catch (error) {
    if (selectedProjectId.value !== project.id) return
    toast.error(error.message || '今日训练加载失败，请稍后重试')
    if (error.status === 404) {
      localStorage.removeItem(LAST_PROJECT_KEY)
    }
  } finally {
    if (selectedProjectId.value === project.id) {
      todayLoading.value = false
    }
  }
}

async function generateCurrentWeekPlan() {
  const project = selectedProject.value
  if (!project || todayGenerating.value) return

  todayGenerating.value = true
  try {
    await generatePlan({
      project_id: project.id,
      week_start: currentWeekStart
    })
    await loadTodayPlan()
    if (selectedProjectId.value === project.id) {
      toast.success('本周训练计划已生成')
    }
  } catch (error) {
    toast.error(error.message || '生成失败，请稍后重试')
  } finally {
    todayGenerating.value = false
  }
}

function isTodayPending(itemId) {
  return todayPendingIds.value.has(itemId)
}

function recalcTodayPlanProgress() {
  if (!todayPlan.value) return
  const items = todayPlan.value.days
    .filter((day) => !day.is_rest)
    .flatMap((day) => day.items)
  const completed = items.filter((item) => item.completed).length
  const total = items.length
  todayPlan.value.progress = {
    completed,
    total,
    rate: total ? Number((completed / total).toFixed(2)) : 0
  }
}

async function toggleTodayItem(item, event) {
  if (!todayPlan.value) return
  if (todayPendingIds.value.has(item.id)) {
    if (event?.target) {
      event.target.checked = Boolean(item.completed)
    }
    return
  }

  const wasCompleted = Boolean(item.completed)
  item.completed = !wasCompleted
  recalcTodayPlanProgress()
  todayPendingIds.value.add(item.id)

  try {
    const data = wasCompleted
      ? await removeCheckin(item.id)
      : await addCheckin(item.id)
    if (typeof data?.completed === 'boolean') {
      item.completed = data.completed
    }
    if (data?.progress) {
      todayPlan.value.progress = data.progress
    } else {
      recalcTodayPlanProgress()
    }
  } catch (error) {
    item.completed = wasCompleted
    recalcTodayPlanProgress()
    toast.error(error.message || '打卡失败，请稍后重试')
    if (error.status === 404) {
      await loadTodayPlan()
    }
  } finally {
    todayPendingIds.value.delete(item.id)
  }
}

async function loadProjects() {
  loading.value = true
  todayLoading.value = true
  try {
    projects.value = await listProjects()
    await resolveInitialProject()
  } catch (error) {
    toast.error(error.message)
  } finally {
    loading.value = false
  }
  await loadTodayPlan()
}

onMounted(loadProjects)

function openCreate() {
  editingProject.value = null
  modalOpen.value = true
}

async function openEdit(project) {
  try {
    editingProject.value = await getProject(project.id)
    modalOpen.value = true
  } catch (error) {
    toast.error(error.message)
  }
}

function closeModal() {
  if (submitting.value) return
  modalOpen.value = false
  editingProject.value = null
}

async function handleSubmit(payload) {
  submitting.value = true
  try {
    if (editingProject.value) {
      await updateProject(editingProject.value.id, payload)
      toast.success('项目已更新')
      modalOpen.value = false
      editingProject.value = null
      await loadProjects()
    } else {
      const data = await createProject(payload)
      localStorage.setItem(LAST_PROJECT_KEY, String(data.project_id))
      toast.success('项目创建成功，教练已准备好欢迎语')
      modalOpen.value = false
      await router.push({ name: 'chat', params: { projectId: data.project_id } })
    }
  } catch (error) {
    toast.error(error.message)
  } finally {
    submitting.value = false
  }
}

function askDelete(project) {
  deletingProject.value = project
  confirmOpen.value = true
}

async function confirmDelete() {
  if (!deletingProject.value) return
  deleting.value = true
  try {
    const deletedId = String(deletingProject.value.id)
    await deleteProject(deletingProject.value.id)
    if (localStorage.getItem(LAST_PROJECT_KEY) === deletedId) {
      localStorage.removeItem(LAST_PROJECT_KEY)
    }
    toast.success('项目已删除')
    confirmOpen.value = false
    deletingProject.value = null
    await loadProjects()
  } catch (error) {
    toast.error(error.message)
  } finally {
    deleting.value = false
  }
}

function cancelDelete() {
  if (deleting.value) return
  confirmOpen.value = false
  deletingProject.value = null
}

function enterProject(project) {
  rememberProject(project)
  router.push({ name: 'chat', params: { projectId: project.id } })
}

function enterPlan(project) {
  rememberProject(project)
  router.push({ name: 'plan', params: { projectId: project.id } })
}

function logout() {
  auth.logout()
  router.replace('/login')
}
</script>

<template>
  <div class="project-page">
    <header class="topbar container">
      <router-link class="brand" to="/">
        <span class="brand-mark">F</span>
        <span>燃动 FitCoach</span>
      </router-link>

      <div class="topbar-right">
        <div class="user-chip">
          <span class="avatar">{{ userInitial }}</span>
          <span class="username">{{ username }}</span>
        </div>
        <button class="btn btn-ghost btn-sm" type="button" @click="logout">退出</button>
      </div>
    </header>

    <main class="container">
      <section class="today-dashboard">
        <div class="dashboard-head">
          <div class="dashboard-title">
            <p class="eyebrow">{{ greeting }}，{{ username }}</p>
            <h1>今日训练</h1>
          </div>
          <div class="dashboard-actions">
            <label v-if="projects.length" class="project-picker">
              <span>当前项目</span>
              <select :value="selectedProjectId ?? ''" @change="onProjectChange">
                <option v-for="project in projects" :key="project.id" :value="project.id">
                  {{ project.project_name }}
                </option>
              </select>
            </label>
          </div>
        </div>

        <div v-if="todayLoading" class="today-card today-loading" aria-hidden="true">
          <div class="skeleton today-skeleton-title" />
          <div class="skeleton today-skeleton-line" />
          <div class="skeleton today-skeleton-line short" />
        </div>

        <article v-else-if="!selectedProject" class="today-card today-empty">
          <div class="today-card-head">
            <div class="today-card-title">
              <p class="eyebrow">TODAY</p>
              <h2>今天练什么？</h2>
            </div>
          </div>
          <p>还没有健身项目。创建项目后，这里会显示今天该练什么。</p>
          <button class="btn btn-primary" type="button" @click="openCreate">创建第一个项目</button>
        </article>

        <article
          v-else
          :class="[
            'today-card',
            {
              'today-rest-card': todayState === 'current' && todayDay?.is_rest,
              'today-empty': todayState !== 'current'
            }
          ]"
        >
          <div class="today-card-head">
            <div class="today-card-title">
              <p class="eyebrow">TODAY</p>
              <h2>{{ selectedProject.project_name }}</h2>
              <p v-if="todayState === 'current' && todayDay" class="today-focus">
                {{ todayDay.is_rest ? '今天是休息日' : `今天：${todayDay.focus}` }}
              </p>
            </div>
            <router-link
              v-if="fullPlanLink"
              :to="fullPlanLink"
              class="today-link"
              @click="rememberSelectedProject"
            >
              查看完整计划
            </router-link>
          </div>

          <template v-if="todayState === 'current' && todayDay">
            <div v-if="todayDay.is_rest" class="today-rest">
              今天是休息日。恢复也是训练的一部分，明天继续。
            </div>
            <div v-else class="today-training">
              <div class="today-progress-head">
                <strong>完成 {{ todayStats.completed }}/{{ todayStats.total }}</strong>
                <span>{{ todayPercent }}%</span>
              </div>
              <div class="today-progress-track">
                <i :style="{ width: `${todayPercent}%` }" />
              </div>
              <div class="today-week-progress">
                <span>本周 {{ todayPlanProgress.completed }}/{{ todayPlanProgress.total }}</span>
                <span>{{ todayPlanPercent }}%</span>
              </div>
              <ul class="today-item-list">
                <li
                  v-for="item in todayDay.items"
                  :key="item.id"
                  :class="['today-item', { done: item.completed, pending: isTodayPending(item.id) }]"
                >
                  <label class="today-check">
                    <input
                      type="checkbox"
                      :checked="item.completed"
                      :disabled="isTodayPending(item.id)"
                      :aria-label="`${item.exercise} 打卡`"
                      @change="toggleTodayItem(item, $event)"
                    />
                  </label>
                  <div class="today-item-content">
                    <div class="today-item-head">
                      <strong>{{ item.exercise }}</strong>
                      <span>{{ item.sets }} 组 × {{ item.reps }}</span>
                    </div>
                    <p v-if="item.note" class="today-item-note">{{ item.note }}</p>
                  </div>
                </li>
              </ul>
            </div>
          </template>

          <div v-else class="today-empty-body">
            <p>{{ todayNoPlanMessage }}</p>
            <div class="today-empty-actions">
              <button
                class="btn btn-primary"
                type="button"
                :disabled="todayGenerating"
                @click="generateCurrentWeekPlan"
              >
                <span v-if="todayGenerating" class="spinner" />
                {{ todayGenerating ? '生成中，通常 10-40 秒' : '生成本周计划' }}
              </button>
              <router-link
                v-if="futurePlanLink"
                :to="futurePlanLink"
                class="btn btn-ghost btn-sm"
                @click="rememberSelectedProject"
              >
                {{ futurePlanLabel }}
              </router-link>
            </div>
          </div>
        </article>

        <div class="week-strip" aria-label="本周训练概览">
          <div
            v-for="cell in weekCells"
            :key="cell.key"
            :class="['week-cell', { today: cell.isToday }]"
          >
            <span class="week-label">{{ cell.label }}</span>
            <span class="week-date">{{ cell.date }}</span>
            <span class="week-focus">{{ cell.focus }}</span>
            <span :class="['week-done', { has: cell.completed > 0 }]">{{ cell.done }}</span>
          </div>
        </div>
      </section>

      <section class="hero projects-heading">
        <div class="hero-copy">
          <p class="eyebrow">MY PROJECTS</p>
          <h1>我的项目</h1>
          <p class="sub">
            每个项目拥有独立档案与对话记忆，切换项目即可切换教练上下文。
          </p>
        </div>
        <button class="btn btn-primary" type="button" @click="openCreate">
          <span class="plus">+</span>
          创建新项目
        </button>
      </section>

      <div v-if="loading" class="grid" aria-hidden="true">
        <div v-for="index in 3" :key="index" class="skeleton skeleton-card" />
      </div>

      <div v-else-if="projects.length" class="grid">
        <article
          v-for="project in projects"
          :key="project.id"
          class="project-card"
          role="button"
          tabindex="0"
          @click="enterProject(project)"
          @keydown.enter.self="enterProject(project)"
        >
          <div class="card-top">
            <span class="tag">{{ project.goal }}</span>
            <div class="card-actions">
              <button
                class="icon-btn"
                type="button"
                title="编辑项目"
                aria-label="编辑项目"
                @click.stop="openEdit(project)"
              >
                <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
                  <path
                    d="m12.9 3.6 3.5 3.5M4.2 15.8l.9-4.6L13.9 2.4a1.5 1.5 0 0 1 2.1 0l1.6 1.6a1.5 1.5 0 0 1 0 2.1L8.8 14.9l-4.6.9Z"
                    stroke="currentColor"
                    stroke-width="1.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                </svg>
              </button>
              <button
                class="icon-btn danger"
                type="button"
                title="删除项目"
                aria-label="删除项目"
                @click.stop="askDelete(project)"
              >
                <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
                  <path
                    d="M3.5 5.5h13M8 5.5V3.8h4v1.7M5.2 5.5l.7 10.2h8.2l.7-10.2M8.2 8.5v4.5m3.6-4.5v4.5"
                    stroke="currentColor"
                    stroke-width="1.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                </svg>
              </button>
            </div>
          </div>

          <div class="card-body">
            <h2>{{ project.project_name }}</h2>
            <p class="card-date">创建于 {{ (project.create_time || '').slice(0, 10) }}</p>
          </div>

          <div class="card-footer">
            <span class="card-note">独立对话记忆</span>
            <div class="card-footer-actions">
              <button class="plan-link" type="button" @click.stop="enterPlan(project)">
                训练计划
              </button>
              <span class="card-cta">
                进入项目
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                  <path d="M2.5 7h8M7.5 3.5 11 7l-3.5 3.5" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
            </div>
          </div>
        </article>

        <button class="create-card" type="button" @click="openCreate">
          <span class="create-inner">
            <span class="plus-circle">+</span>
            <strong>创建新项目</strong>
            <span class="create-hint">为新的目标建立独立档案</span>
          </span>
        </button>
      </div>

      <div v-else class="empty">
        <div class="empty-art">
          <svg width="56" height="56" viewBox="0 0 48 48" fill="none">
            <path
              d="M10 20v8M14.5 17v14M33.5 17v14M38 20v8M14.5 24h19"
              stroke="currentColor"
              stroke-width="2.4"
              stroke-linecap="round"
            />
          </svg>
        </div>
        <p class="eyebrow">START HERE</p>
        <h2>还没有训练项目</h2>
        <p>创建第一个项目，让 AI 教练了解你的目标、身体情况与饮食偏好。</p>
        <button class="btn btn-primary" type="button" @click="openCreate">创建第一个项目</button>
      </div>
    </main>

    <ProjectFormModal
      :open="modalOpen"
      :project="editingProject"
      :loading="submitting"
      @close="closeModal"
      @submit="handleSubmit"
    />

    <ConfirmDialog
      :open="confirmOpen"
      :loading="deleting"
      title="删除这个项目？"
      :message="`删除后，「${deletingProject?.project_name || ''}」下的全部对话记录将一并清除，且无法恢复。`"
      @confirm="confirmDelete"
      @cancel="cancelDelete"
    />
  </div>
</template>

<style scoped>
.project-page {
  min-height: 100vh;
  padding-bottom: 80px;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 86px;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.user-chip {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 5px 14px 5px 5px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.7);
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 600;
}

.hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 28px;
  padding: 54px 0 38px;
}

.hero-copy {
  max-width: 640px;
}

.hero h1 {
  margin: 0 0 12px;
  font-size: clamp(34px, 4vw, 48px);
  font-weight: 800;
  line-height: 1.08;
  letter-spacing: -0.035em;
}

.hero .sub {
  margin: 0;
  color: var(--muted);
  font-size: 14.5px;
  line-height: 1.75;
}

.plus {
  font-size: 18px;
  font-weight: 500;
  line-height: 0;
}

/* ---------- 今日训练 ---------- */
.today-dashboard {
  padding: 30px 0 8px;
}

.dashboard-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.dashboard-title .eyebrow {
  margin-bottom: 6px;
}

.dashboard-title h1 {
  margin: 0;
  font-size: clamp(30px, 4vw, 42px);
  font-weight: 800;
  line-height: 1.08;
  letter-spacing: -0.035em;
}

.dashboard-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.project-picker {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 9px 6px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: var(--shadow-sm);
}

.project-picker > span {
  color: var(--muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  white-space: nowrap;
}

.project-picker select {
  max-width: 220px;
  padding: 5px 4px;
  border: none;
  outline: none;
  background: transparent;
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 800;
  cursor: pointer;
}

.today-card {
  min-width: 0;
  padding: 22px 24px;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.today-card.today-loading {
  display: grid;
  gap: 12px;
  min-height: 158px;
  align-content: center;
}

.today-skeleton-title {
  width: 38%;
  height: 22px;
  border-radius: 999px;
}

.today-skeleton-line {
  width: 92%;
  height: 13px;
  border-radius: 999px;
}

.today-skeleton-line.short {
  width: 58%;
}

.today-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.today-card-title {
  min-width: 0;
}

.today-card-title .eyebrow {
  margin-bottom: 5px;
}

.today-card-title h2 {
  margin: 0;
  font-size: 24px;
  font-weight: 800;
  line-height: 1.2;
  letter-spacing: -0.025em;
  overflow-wrap: anywhere;
}

.today-focus {
  margin: 6px 0 0;
  color: var(--brand);
  font-size: 14px;
  font-weight: 700;
}

.today-link {
  flex-shrink: 0;
  padding: 7px 0;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
  white-space: nowrap;
}

.today-link:hover {
  color: var(--brand-deep);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.today-rest {
  margin-top: 18px;
  padding: 17px;
  border-radius: 16px;
  background: #f0f2ed;
  color: #6f7b72;
  font-size: 14px;
  line-height: 1.7;
}

.today-rest-card {
  background: #fbfcf8;
}

.today-training {
  margin-top: 17px;
}

.today-progress-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  color: var(--ink-3);
  font-size: 12px;
}

.today-progress-head strong {
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 800;
}

.today-progress-head span {
  color: var(--brand);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.today-progress-track {
  height: 7px;
  margin-top: 7px;
  overflow: hidden;
  border-radius: 999px;
  background: #e8eee3;
}

.today-progress-track i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--brand), #54a877);
  transition: width 0.22s ease;
}

.today-week-progress {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-top: 6px;
  color: #758b85;
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.today-week-progress span:first-child {
  font-weight: 700;
}

.today-week-progress span:last-child {
  color: var(--brand);
  font-weight: 800;
}

.today-item-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
  margin: 15px 0 0;
  padding: 0;
  list-style: none;
}

.today-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
  padding: 12px 14px;
  border: 1px solid #edf0e9;
  border-radius: 14px;
  background: var(--surface-soft);
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease;
}

.today-item.done {
  border-color: #dbe9cf;
  background: #f6faef;
}

.today-item.pending {
  background: #fafcf6;
}

.today-check {
  display: flex;
  flex-shrink: 0;
  padding-top: 2px;
}

.today-check input {
  width: 18px;
  height: 18px;
  margin: 0;
  accent-color: var(--brand);
  cursor: pointer;
}

.today-check input:disabled {
  cursor: wait;
  opacity: 0.55;
}

.today-item-content {
  flex: 1;
  min-width: 0;
}

.today-item-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 12px;
  flex-wrap: wrap;
}

.today-item-head strong {
  min-width: 0;
  font-size: 14px;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.today-item-head span {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
  white-space: nowrap;
}

.today-item-note {
  margin: 6px 0 0;
  color: var(--ink-3);
  font-size: 11.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.today-card.today-empty {
  background: rgba(255, 255, 255, 0.7);
}

.today-empty-body {
  margin-top: 16px;
}

.today-empty-body > p {
  margin: 0;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.7;
}

.today-empty-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 16px;
}

.today-empty-actions .btn {
  width: auto;
}

.today-dashboard > .today-empty {
  text-align: left;
}

.week-strip {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
  margin-top: 14px;
}

.week-cell {
  min-width: 0;
  padding: 10px 6px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.62);
  text-align: center;
  transition:
    border-color 0.18s ease,
    background-color 0.18s ease;
}

.week-cell.today {
  border-color: var(--brand);
  background: var(--brand-soft);
  box-shadow: 0 0 0 3px rgba(23, 105, 74, 0.07);
}

.week-label {
  display: block;
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 800;
  white-space: nowrap;
}

.week-cell.today .week-label {
  color: var(--brand-deep);
}

.week-date {
  display: block;
  margin-top: 3px;
  color: var(--ink-2);
  font-size: 11px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.week-focus {
  display: block;
  margin-top: 5px;
  overflow: hidden;
  color: var(--ink-3);
  font-size: 10.5px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.week-done {
  display: block;
  margin-top: 4px;
  overflow: hidden;
  color: var(--muted);
  font-size: 10px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.week-done.has {
  color: var(--brand);
  font-weight: 800;
}

.week-cell.today .week-done {
  color: var(--brand-deep);
}

.hero.projects-heading {
  align-items: flex-end;
  padding: 34px 0 22px;
}

.hero.projects-heading h1 {
  margin-bottom: 8px;
  font-size: clamp(27px, 3vw, 34px);
}

.hero.projects-heading .eyebrow {
  margin-bottom: 8px;
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 20px;
}

.skeleton-card {
  min-height: 206px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
}

.project-card {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-height: 206px;
  padding: 24px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  transition:
    transform 0.22s ease,
    box-shadow 0.22s ease,
    border-color 0.22s ease;
}

.project-card:hover {
  transform: translateY(-4px);
  border-color: var(--line-strong);
  box-shadow: var(--shadow-lg);
}

.project-card:focus-visible {
  outline: 2px solid var(--brand);
  outline-offset: 3px;
}

.card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.card-top .tag {
  max-width: 72%;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-actions {
  display: flex;
  gap: 2px;
  opacity: 0.75;
  transition: opacity 0.2s ease;
}

.project-card:hover .card-actions,
.project-card:focus-within .card-actions {
  opacity: 1;
}

.card-body h2 {
  margin: 0 0 8px;
  font-size: 21px;
  font-weight: 800;
  line-height: 1.3;
  letter-spacing: -0.02em;
  word-break: break-word;
}

.card-date {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

.card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  margin-top: auto;
  padding-top: 16px;
  border-top: 1px dashed var(--line);
  color: var(--muted);
  font-size: 11.5px;
}

.card-footer-actions {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.plan-link {
  padding: 5px 10px;
  border: 1px solid rgba(23, 105, 74, 0.16);
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease;
}

.plan-link:hover {
  border-color: rgba(23, 105, 74, 0.3);
  background: #dcefe2;
}

.card-cta {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
}

.project-card:hover .card-cta {
  gap: 8px;
}

.card-cta svg {
  transition: transform 0.2s ease;
}

.project-card:hover .card-cta svg {
  transform: translateX(2px);
}

.create-card {
  display: grid;
  place-items: center;
  min-height: 206px;
  padding: 24px;
  border: 1.5px dashed var(--line-strong);
  border-radius: var(--radius);
  background: rgba(255, 255, 255, 0.38);
  color: var(--muted);
  text-align: center;
  transition:
    background-color 0.2s ease,
    border-color 0.2s ease,
    color 0.2s ease;
}

.create-card:hover {
  border-color: var(--brand);
  background: rgba(255, 255, 255, 0.85);
  color: var(--brand);
}

.create-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.plus-circle {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  margin-bottom: 8px;
  border-radius: 50%;
  background: var(--lime-soft);
  color: var(--brand-deep);
  font-size: 23px;
  font-weight: 400;
  transition: transform 0.2s ease;
}

.create-card:hover .plus-circle {
  transform: rotate(90deg);
}

.create-inner strong {
  color: var(--ink-2);
  font-size: 14px;
}

.create-hint {
  font-size: 11.5px;
}

.empty {
  max-width: 440px;
  margin: 64px auto 0;
  text-align: center;
}

.empty-art {
  display: grid;
  place-items: center;
  width: 120px;
  height: 120px;
  margin: 0 auto 26px;
  border: 1px solid #dce7d1;
  border-radius: 36px;
  background: linear-gradient(145deg, #f7fbe9, #e9f3dc);
  color: var(--brand);
  box-shadow: var(--shadow-sm);
}

.empty h2 {
  margin: 0 0 10px;
  font-size: 26px;
  letter-spacing: -0.03em;
}

.empty p:not(.eyebrow) {
  margin: 0 0 24px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.75;
}

@media (max-width: 720px) {
  .topbar {
    height: 72px;
  }

  .username {
    display: none;
  }

  .user-chip {
    padding: 4px;
  }

  .hero {
    align-items: flex-start;
    flex-direction: column;
    gap: 22px;
    padding: 36px 0 28px;
  }

  .today-dashboard {
    padding-top: 24px;
  }

  .dashboard-head {
    align-items: flex-start;
    flex-direction: column;
    gap: 12px;
  }

  .dashboard-title h1 {
    font-size: 30px;
  }

  .dashboard-actions {
    width: 100%;
  }

  .project-picker {
    width: 100%;
    justify-content: space-between;
  }

  .project-picker select {
    max-width: none;
    flex: 1;
    text-align: right;
  }

  .today-card {
    padding: 18px;
  }

  .today-card-title h2 {
    font-size: 22px;
  }

  .week-strip {
    gap: 5px;
  }

  .week-cell {
    padding: 8px 3px;
    border-radius: 12px;
  }

  .week-label {
    font-size: 9.5px;
  }

  .week-date {
    font-size: 10px;
  }

  .week-focus,
  .week-done {
    font-size: 9.5px;
  }

  .hero.projects-heading {
    padding: 26px 0 20px;
  }

  .grid {
    grid-template-columns: 1fr;
  }

  .card-actions {
    opacity: 1;
  }
}
</style>
