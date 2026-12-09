<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { addCheckin, getCurrentPlan, listProjects, removeCheckin } from '../api'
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
const pendingIds = ref(new Set())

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

const username = computed(() => auth.username || '训练者')
const userInitial = computed(() => username.value.slice(0, 1).toUpperCase())
const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '早上好'
  if (hour < 18) return '下午好'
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
const weekProgress = computed(() => {
  if (!plan.value) return { completed: 0, total: 0, percent: 0 }
  const items = plan.value.days.filter((day) => !day.is_rest).flatMap((day) => day.items)
  const completed = items.filter((item) => item.completed).length
  return {
    completed,
    total: items.length,
    percent: items.length ? Math.round((completed / items.length) * 100) : 0
  }
})
const todayTitle = computed(() => {
  if (!plan.value) return '本周还没有训练计划'
  if (!todayDay.value) return '今天没有安排'
  if (todayDay.value.is_rest) return '今天是休息日'
  return todayDay.value.focus || '今天训练'
})
const coachLink = computed(() => {
  if (!activeProject.value) return { name: 'projects' }
  return { name: 'chat', params: { projectId: activeProject.value.id } }
})
const planLink = computed(() => {
  if (!activeProject.value) return { name: 'projects' }
  return { name: 'plan', params: { projectId: activeProject.value.id }, query: { week_start: weekStart } }
})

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
    projects.value = await listProjects()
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

async function toggleItem(item) {
  if (!plan.value || pendingIds.value.has(item.id)) return
  const wasCompleted = Boolean(item.completed)
  item.completed = !wasCompleted
  pendingIds.value.add(item.id)
  try {
    const data = wasCompleted ? await removeCheckin(item.id) : await addCheckin(item.id)
    if (typeof data?.completed === 'boolean') item.completed = data.completed
  } catch (error) {
    item.completed = wasCompleted
    toast.error(error.message || '打卡失败，请稍后重试')
  } finally {
    pendingIds.value.delete(item.id)
  }
}

function openProject(project) {
  localStorage.setItem(LAST_PROJECT_KEY, String(project.id))
  router.push({ name: 'chat', params: { projectId: project.id } })
}

onMounted(load)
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
      <section class="hello">
        <p class="eyebrow">{{ todayLabel }}</p>
        <h1>{{ greeting }}，{{ username }}</h1>
      </section>

      <section v-if="loading" class="card today-card">
        <div class="skeleton line w40" />
        <div class="skeleton line" />
        <div class="skeleton line w70" />
      </section>

      <section v-else-if="!projects.length" class="card empty-card">
        <p class="eyebrow">START HERE</p>
        <h2>先建一个训练项目</h2>
        <p>项目决定 AI 教练要了解的目标与身体情况，建好之后今天该练什么就会出现在这里。</p>
        <button class="btn btn-primary" type="button" @click="router.push({ name: 'projects' })">
          去创建项目
        </button>
      </section>

      <section v-else class="card today-card">
        <div class="today-head">
          <div>
            <p class="eyebrow">今日训练</p>
            <h2>{{ todayTitle }}</h2>
            <p class="today-sub">{{ activeProject?.project_name }}</p>
          </div>
          <router-link :to="planLink" class="today-more">完整计划</router-link>
        </div>

        <div v-if="planLoading" class="today-loading">
          <div class="skeleton line" />
          <div class="skeleton line w70" />
        </div>

        <template v-else-if="todayDay && !todayDay.is_rest">
          <div class="today-bar">
            <div class="bar-head">
              <strong>完成 {{ todayStats.completed }}/{{ todayStats.total }}</strong>
              <span>{{ todayStats.percent }}%</span>
            </div>
            <div class="bar"><i :style="{ width: `${todayStats.percent}%` }" /></div>
            <p class="bar-week">本周 {{ weekProgress.completed }}/{{ weekProgress.total }} · {{ weekProgress.percent }}%</p>
          </div>

          <ul class="today-list">
            <li
              v-for="item in todayItems"
              :key="item.id"
              :class="['today-item', { done: item.completed }]"
            >
              <input
                type="checkbox"
                :checked="item.completed"
                :disabled="pendingIds.has(item.id)"
                :aria-label="`${item.exercise} 打卡`"
                @change="toggleItem(item)"
              />
              <div>
                <strong>{{ item.exercise }}</strong>
                <span>{{ item.sets }} 组 × {{ item.reps }}</span>
              </div>
            </li>
          </ul>
        </template>

        <p v-else-if="todayDay?.is_rest" class="today-rest">休息日。恢复也是训练的一部分。</p>
        <div v-else class="today-none">
          <p>本周还没有生成计划，先和教练聊几句，再生成一周安排。</p>
          <router-link :to="coachLink" class="btn btn-primary btn-sm">去找教练</router-link>
        </div>
      </section>

      <section class="quick">
        <router-link :to="coachLink" class="quick-item">
          <span class="quick-ic">AI</span>
          <span>
            <strong>AI 教练</strong>
            <em>问问练什么、怎么吃</em>
          </span>
        </router-link>
        <router-link :to="planLink" class="quick-item">
          <span class="quick-ic">PL</span>
          <span>
            <strong>训练计划</strong>
            <em>一周安排与打卡</em>
          </span>
        </router-link>
        <router-link :to="{ name: 'community' }" class="quick-item">
          <span class="quick-ic">CM</span>
          <span>
            <strong>社区</strong>
            <em>看别人怎么练</em>
          </span>
        </router-link>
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
    </main>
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

@media (max-width: 480px) {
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