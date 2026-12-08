<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import {
  addCheckin,
  generatePlan,
  getCurrentPlan,
  getExercises,
  getProject,
  removeCheckin
} from '../api'
import { useToast } from '../composables/useToast'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const project = ref(null)
const plan = ref(null)
const pageLoading = ref(true)
const loadError = ref('')
const generating = ref(false)
const confirmOpen = ref(false)
const forceConfirmOpen = ref(false)
const conflictCount = ref(null)
const pendingIds = ref(new Set())

const routeWeekStart = computed(() => {
  const value = route.query.week_start
  return typeof value === 'string' && value ? value : null
})
const projectId = computed(() => Number(route.params.projectId))

function parseDateOnly(value) {
  const [year, month, day] = String(value).split('-').map(Number)
  return new Date(year, month - 1, day)
}

function formatWeekRange(value) {
  const start = parseDateOnly(value)
  const end = new Date(start.getFullYear(), start.getMonth(), start.getDate() + 6)
  const fmt = (date) =>
    `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
  return `${fmt(start)} - ${fmt(end)}`
}

const WEEKDAY_SHORT = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

/** 把「第 N 天」换算成真实日期，并标出是不是今天。 */
function dayDateInfo(day) {
  const empty = { date: '', weekday: '', isToday: false }
  if (!plan.value?.week_start) return empty
  const base = parseDateOnly(plan.value.week_start)
  const index = Number(day?.day_index) || 0
  const target = new Date(base.getFullYear(), base.getMonth(), base.getDate() + index)
  const today = new Date()
  const isToday =
    target.getFullYear() === today.getFullYear() &&
    target.getMonth() === today.getMonth() &&
    target.getDate() === today.getDate()
  return {
    date: `${String(target.getMonth() + 1).padStart(2, '0')}/${String(target.getDate()).padStart(2, '0')}`,
    weekday: WEEKDAY_SHORT[(target.getDay() + 6) % 7],
    isToday
  }
}

const displayWeekLabel = computed(() => {
  if (plan.value?.week_label) return plan.value.week_label
  if (routeWeekStart.value) return formatWeekRange(routeWeekStart.value)
  return null
})

const trainingDays = computed(() =>
  plan.value ? plan.value.days.filter((day) => !day.is_rest).length : 0
)
const totalItems = computed(() =>
  plan.value
    ? plan.value.days.reduce((total, day) => total + day.items.length, 0)
    : 0
)
const displayProgress = computed(() => {
  if (!plan.value) return { completed: 0, total: 0, rate: 0 }
  const progress = plan.value.progress
  if (
    progress &&
    Number.isFinite(progress.completed) &&
    Number.isFinite(progress.total)
  ) {
    return progress
  }
  const items = plan.value.days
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
const completionPercent = computed(() =>
  Math.round((displayProgress.value.rate || 0) * 100)
)

async function loadPage() {
  pageLoading.value = true
  loadError.value = ''
  try {
    const [detail, current] = await Promise.all([
      getProject(projectId.value),
      getCurrentPlan(projectId.value, routeWeekStart.value)
    ])
    project.value = detail
    plan.value = current
  } catch (error) {
    loadError.value = error.message || '计划加载失败，请稍后重试'
    toast.error(loadError.value)
  } finally {
    pageLoading.value = false
  }
}

onMounted(loadPage)

// ---------- 动作说明 ----------
const exerciseLib = ref([])
const activeExercise = ref(null)

function normalizeName(value) {
  return String(value || '').trim().toLowerCase().replace(/\s+/g, '')
}

/** 匹配顺序：标准名 → 别名 → 包含关系（取最长命中），兼容模型写的口语名称。 */
function exerciseDetail(name) {
  const key = normalizeName(name)
  if (!key) return null

  for (const item of exerciseLib.value) {
    if (normalizeName(item.name) === key) return item
  }
  for (const item of exerciseLib.value) {
    for (const alias of item.aliases || []) {
      if (normalizeName(alias) === key) return item
    }
  }

  let best = null
  let bestLength = 0
  for (const item of exerciseLib.value) {
    const candidates = [item.name, ...(item.aliases || [])]
    for (const candidate of candidates) {
      const token = normalizeName(candidate)
      if (!token) continue
      if ((key.includes(token) || token.includes(key)) && token.length > bestLength) {
        best = item
        bestLength = token.length
      }
    }
  }
  return best
}

function openExercise(name) {
  const detail = exerciseDetail(name)
  if (!detail) {
    toast.error('这个动作暂时没有收录说明')
    return
  }
  activeExercise.value = detail
}

function closeExercise() {
  activeExercise.value = null
}

async function loadExercises() {
  try {
    exerciseLib.value = await getExercises()
  } catch {
    // 动作说明是辅助功能，加载失败不影响打卡主流程
    exerciseLib.value = []
  }
}

loadExercises()

function goBack() {
  router.push({ name: 'projects' })
}

async function reloadCurrentPlan() {
  try {
    plan.value = await getCurrentPlan(projectId.value)
  } catch (error) {
    toast.error(error.message || '计划刷新失败，请稍后重试')
  }
}

function recalcProgress() {
  if (!plan.value) return
  const items = plan.value.days
    .filter((day) => !day.is_rest)
    .flatMap((day) => day.items)
  const completed = items.filter((item) => item.completed).length
  const total = items.length
  plan.value.progress = {
    completed,
    total,
    rate: total ? Number((completed / total).toFixed(2)) : 0
  }
}

function dayProgress(day) {
  const total = day.items.length
  const completed = day.items.filter((item) => item.completed).length
  return {
    completed,
    total,
    rate: total ? completed / total : 0
  }
}

function isPending(itemId) {
  return pendingIds.value.has(itemId)
}

async function toggleCheckin(item, event) {
  if (!plan.value) return
  if (pendingIds.value.has(item.id)) {
    if (event?.target) {
      event.target.checked = Boolean(item.completed)
    }
    return
  }

  const wasCompleted = Boolean(item.completed)
  item.completed = !wasCompleted
  recalcProgress()
  pendingIds.value.add(item.id)

  try {
    const data = wasCompleted
      ? await removeCheckin(item.id)
      : await addCheckin(item.id)
    if (typeof data?.completed === 'boolean') {
      item.completed = data.completed
    }
    if (data?.progress) {
      plan.value.progress = data.progress
    } else {
      recalcProgress()
    }
  } catch (error) {
    item.completed = wasCompleted
    recalcProgress()
    toast.error(error.message || '打卡失败，请稍后重试')
    if (error.status === 404) {
      await reloadCurrentPlan()
    }
  } finally {
    pendingIds.value.delete(item.id)
  }
}

async function generate(weekStart, force = false) {
  if (generating.value || !project.value) return

  generating.value = true
  try {
    const payload = { project_id: projectId.value }
    if (weekStart) {
      payload.week_start = weekStart
    }
    if (force) {
      payload.force = true
    }
    const hadPlan = Boolean(plan.value)
    const data = await generatePlan(payload)
    plan.value = data
    conflictCount.value = null
    toast.success(hadPlan ? '训练计划已更新' : '训练计划已生成')
  } catch (error) {
    if (error.status === 409) {
      const match = String(error.message || '').match(
        /本周已有\s*(\d+)\s*条打卡记录/
      )
      conflictCount.value = match ? Number(match[1]) : null
      forceConfirmOpen.value = true
      return
    }
    toast.error(error.message || '生成失败，请稍后重试')
  } finally {
    generating.value = false
    confirmOpen.value = false
  }
}

function generateCurrentWeek() {
  if (generating.value || !project.value) return
  generate(routeWeekStart.value || undefined)
}

function requestRegenerate() {
  if (!plan.value || generating.value) return
  confirmOpen.value = true
}

async function confirmRegenerate() {
  if (generating.value) return
  confirmOpen.value = false
  await generate(plan.value?.week_start, false)
}

function cancelRegenerate() {
  if (generating.value) return
  confirmOpen.value = false
}

async function confirmForceRegenerate() {
  if (generating.value) return
  forceConfirmOpen.value = false
  await generate(plan.value?.week_start, true)
}

function cancelForceRegenerate() {
  if (generating.value) return
  forceConfirmOpen.value = false
  conflictCount.value = null
}
</script>

<template>
  <div class="plan-page">
    <header class="plan-topbar">
      <button class="icon-btn back-btn" type="button" aria-label="返回项目列表" @click="goBack">
        <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
          <path d="M11.5 4 6 10l5.5 6M6.4 10h8.4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <span class="back-text">项目列表</span>
      </button>

      <div class="plan-title">
        <div class="title-line">
          <h1>{{ project?.project_name || '训练计划' }}</h1>
          <span v-if="project" class="tag">{{ project.goal }}</span>
        </div>
        <p>{{ displayWeekLabel ? `${displayWeekLabel} · 结构化周计划` : 'AI 生成的一周训练安排' }}</p>
      </div>

      <div class="topbar-spacer" />

      <button
        v-if="plan && !loadError"
        class="btn btn-ghost btn-sm"
        type="button"
        :disabled="generating"
        @click="requestRegenerate"
      >
        <span v-if="generating" class="spinner spinner-dark" />
        {{ generating ? '生成中…' : '重新生成' }}
      </button>
    </header>

    <main class="plan-main">
      <div v-if="pageLoading" class="plan-skeleton" aria-hidden="true">
        <div class="skeleton skeleton-head" />
        <div v-for="index in 4" :key="index" class="skeleton skeleton-day" />
      </div>

      <div v-else-if="loadError" class="load-error-card">
        <div class="error-icon">!</div>
        <h2>计划加载失败</h2>
        <p>{{ loadError }}</p>
        <div class="error-actions">
          <button class="btn btn-ghost" type="button" @click="goBack">返回项目列表</button>
          <button class="btn btn-primary" type="button" @click="loadPage">重新加载</button>
        </div>
      </div>

      <template v-else>
        <section v-if="!plan" class="empty-plan">
          <div class="empty-icon">
            <svg width="40" height="40" viewBox="0 0 48 48" fill="none">
              <path
                d="M10 20v8M14.5 17v14M33.5 17v14M38 20v8M14.5 24h19"
                stroke="currentColor"
                stroke-width="2.4"
                stroke-linecap="round"
              />
            </svg>
          </div>
          <p class="eyebrow">WEEKLY PLAN</p>
          <h2>还没有训练计划</h2>
          <p class="empty-copy">
            根据你的目标、伤病情况和可用器械，生成一份按天拆分的可执行训练计划。
          </p>
          <p class="empty-hint">通常 10-40 秒，生成较慢时请耐心等待</p>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="generating || !project"
            @click="generateCurrentWeek"
          >
            <span v-if="generating" class="spinner" />
            {{ generating ? '正在生成本周计划…' : '生成本周训练计划' }}
          </button>
        </section>

        <template v-else>
          <section class="plan-summary">
            <div class="summary-copy">
              <p class="eyebrow">WEEK PLAN</p>
              <h2>{{ plan.week_label }}</h2>
              <p v-if="plan.created_at" class="summary-date">生成于 {{ plan.created_at }}</p>
            </div>
            <div class="summary-progress">
              <div class="summary-progress-head">
                <strong>
                  本周已完成 {{ displayProgress.completed }}/{{ displayProgress.total }}
                </strong>
                <span>{{ completionPercent }}%</span>
              </div>
              <div class="progress-track">
                <i :style="{ width: `${completionPercent}%` }" />
              </div>
            </div>
            <div class="summary-stats">
              <div>
                <strong>{{ trainingDays }}</strong>
                <span>训练日</span>
              </div>
              <div>
                <strong>{{ totalItems }}</strong>
                <span>动作</span>
              </div>
            </div>
          </section>

          <div v-if="generating" class="generating-banner" role="status">
            <span class="spinner spinner-dark" />
            正在重新生成，当前计划暂时保留…
          </div>

          <section class="plan-list">
            <article
              v-for="day in plan.days"
              :key="day.day_index"
              :class="['day-card', { rest: day.is_rest }]"
            >
              <header class="day-head">
                <div class="day-title">
                  <h2>
                    {{ day.day_label }}
                    <span v-if="dayDateInfo(day).isToday" class="today-badge">今天</span>
                  </h2>
                  <p class="day-date">
                    {{ dayDateInfo(day).date }} {{ dayDateInfo(day).weekday }}
                    <span v-if="!day.is_rest" class="day-focus"> · {{ day.focus }}</span>
                  </p>
                </div>
                <div v-if="!day.is_rest" class="day-side">
                  <span class="day-count">{{ day.items.length }} 个动作</span>
                  <div class="day-progress">
                    <span>已完成 {{ dayProgress(day).completed }}/{{ dayProgress(day).total }}</span>
                    <div class="mini-progress">
                      <i :style="{ width: `${Math.round(dayProgress(day).rate * 100)}%` }" />
                    </div>
                  </div>
                </div>
                <span v-else class="day-count">休息日</span>
              </header>

              <ul v-if="!day.is_rest" class="item-list">
                <li
                  v-for="item in day.items"
                  :key="item.id"
                  :class="['item-row', { done: item.completed, pending: isPending(item.id) }]"
                >
                  <label class="item-check">
                    <input
                      type="checkbox"
                      :checked="item.completed"
                      :disabled="isPending(item.id)"
                      :aria-label="`${item.exercise} 打卡`"
                      @change="toggleCheckin(item, $event)"
                    />
                  </label>
                  <div class="item-content">
                    <div class="item-head">
                      <strong>{{ item.exercise }}</strong>
                      <span class="item-volume">{{ item.sets }} 组 × {{ item.reps }}</span>
                    </div>
                    <div class="item-meta">
                      休息 {{ item.rest_seconds }}s
                      <button
                        v-if="exerciseDetail(item.exercise)"
                        type="button"
                        class="how-btn"
                        @click="openExercise(item.exercise)"
                      >
                        怎么做
                      </button>
                    </div>
                    <p v-if="item.note" class="item-note">{{ item.note }}</p>
                  </div>
                </li>
              </ul>
            </article>
          </section>
        </template>
      </template>
    </main>

    <!-- 动作说明弹层 -->
    <div
      v-if="activeExercise"
      class="exercise-mask"
      role="dialog"
      aria-modal="true"
      @click.self="closeExercise"
    >
      <div class="exercise-sheet">
        <header class="exercise-head">
          <div>
            <h2>{{ activeExercise.name }}</h2>
            <p class="exercise-sub">
              {{ activeExercise.target }}<template v-if="activeExercise.equipment"> · {{ activeExercise.equipment }}</template>
            </p>
          </div>
          <button class="exercise-close" type="button" aria-label="关闭说明" @click="closeExercise">✕</button>
        </header>

        <div class="exercise-body">
          <h3>怎么做</h3>
          <ol>
            <li v-for="(step, index) in activeExercise.steps" :key="index">{{ step }}</li>
          </ol>

          <template v-if="activeExercise.tips && activeExercise.tips.length">
            <h3>要点</h3>
            <ul>
              <li v-for="(tip, index) in activeExercise.tips" :key="index">{{ tip }}</li>
            </ul>
          </template>

          <template v-if="activeExercise.mistakes && activeExercise.mistakes.length">
            <h3>常见错误</h3>
            <ul class="exercise-mistakes">
              <li v-for="(bad, index) in activeExercise.mistakes" :key="index">{{ bad }}</li>
            </ul>
          </template>

          <p class="exercise-footnote">动作要点仅供参考，如有伤病或疼痛请先咨询专业人士。</p>
        </div>
      </div>
    </div>

    <ConfirmDialog
      :open="confirmOpen"
      title="重新生成本周训练计划？"
      message="会替换本周现有计划，确定继续吗？"
      confirm-text="重新生成"
      @confirm="confirmRegenerate"
      @cancel="cancelRegenerate"
    />

    <ConfirmDialog
      :open="forceConfirmOpen"
      title="本周已有打卡记录"
      :message="conflictCount
        ? `本周已有 ${conflictCount} 条打卡记录，继续生成会清除，确定吗？`
        : '本周已有打卡记录，继续生成会清除，确定吗？'"
      confirm-text="继续生成"
      @confirm="confirmForceRegenerate"
      @cancel="cancelForceRegenerate"
    />
  </div>
</template>

<style scoped>
.plan-page {
  min-height: 100vh;
  padding-bottom: 72px;
}

.plan-topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: 76px;
  padding: 0 24px;
  border-bottom: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.84);
  backdrop-filter: blur(14px);
}

.back-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  width: auto;
  height: 38px;
  padding: 0 14px 0 11px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #ffffff;
  color: var(--ink-2);
}

.back-text {
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
}

.plan-title {
  min-width: 0;
}

.title-line {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.title-line .tag {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.plan-title h1 {
  max-width: 42vw;
  margin: 0;
  overflow: hidden;
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.02em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.plan-title p {
  margin: 2px 0 0;
  color: var(--muted);
  font-size: 11.5px;
}

.topbar-spacer {
  flex: 1;
}

.plan-main {
  width: min(980px, calc(100% - 48px));
  margin: 0 auto;
  padding: 34px 0 48px;
}

.plan-skeleton {
  display: grid;
  gap: 14px;
}

.skeleton-head {
  height: 92px;
  border-radius: 22px;
}

.skeleton-day {
  height: 156px;
  border-radius: 22px;
}

.load-error-card {
  max-width: 520px;
  margin: 44px auto 0;
  padding: 34px 28px;
  border: 1px solid #efcfca;
  border-radius: 24px;
  background: #fffdfc;
  text-align: center;
  box-shadow: var(--shadow-sm);
}

.error-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  margin: 0 auto 14px;
  border-radius: 15px;
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 24px;
  font-weight: 800;
}

.load-error-card h2 {
  margin: 0 0 8px;
  font-size: 21px;
}

.load-error-card p {
  margin: 0;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.7;
}

.error-actions {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 22px;
}

.empty-plan {
  max-width: 580px;
  margin: 42px auto 0;
  padding: 40px 32px;
  border: 1px solid var(--line);
  border-radius: 28px;
  background: #ffffff;
  text-align: center;
  box-shadow: var(--shadow-sm);
}

.empty-icon {
  display: grid;
  place-items: center;
  width: 84px;
  height: 84px;
  margin: 0 auto 22px;
  border: 1px solid #dce7d1;
  border-radius: 26px;
  background: linear-gradient(145deg, #f7fbe9, #e9f3dc);
  color: var(--brand);
}

.empty-plan h2 {
  margin: 0 0 10px;
  font-size: 26px;
  letter-spacing: -0.03em;
}

.empty-copy {
  margin: 0 auto;
  max-width: 430px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.75;
}

.empty-hint {
  margin: 12px 0 24px;
  color: #95a198;
  font-size: 12px;
}

.plan-summary {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 18px;
  padding: 22px 24px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.72);
}

.summary-copy h2 {
  margin: 0;
  font-size: 26px;
  letter-spacing: -0.03em;
}

.summary-date {
  margin: 5px 0 0;
  color: var(--muted);
  font-size: 12px;
}

.summary-progress {
  flex: 1 1 260px;
  min-width: 210px;
  max-width: 380px;
}

.summary-progress-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 7px;
  color: var(--ink-3);
  font-size: 12px;
}

.summary-progress-head strong {
  font-size: 13px;
  font-weight: 800;
  color: var(--ink-2);
}

.summary-progress-head span {
  color: var(--brand);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.progress-track {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: #e8eee3;
}

.progress-track i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--brand), #54a877);
  transition: width 0.22s ease;
}

.summary-stats {
  display: flex;
  gap: 10px;
}

.summary-stats > div {
  min-width: 78px;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #ffffff;
  text-align: center;
}

.summary-stats strong {
  display: block;
  font-size: 22px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.summary-stats span {
  color: var(--muted);
  font-size: 10.5px;
}

.generating-banner {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 14px;
  padding: 11px 15px;
  border: 1px solid #dce9c6;
  border-radius: 14px;
  background: #f8fbe9;
  color: #68784d;
  font-size: 12.5px;
  font-weight: 600;
}

.plan-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.day-card {
  min-width: 0;
  padding: 20px 22px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.day-card.rest {
  border-color: #e2e7df;
  background: #f0f2ed;
  box-shadow: none;
  color: var(--muted);
}

.day-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.day-title {
  min-width: 0;
}

.day-title h2 {
  margin: 0;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.02em;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.today-badge {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--brand);
  color: #fff;
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0;
}

.day-title p.day-date {
  margin: 4px 0 0;
  color: #6b7a70;
  font-size: 12.5px;
  font-weight: 700;
}

.day-title p.day-date .day-focus {
  color: var(--brand);
}

.day-title p {
  margin: 4px 0 0;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 700;
}

.day-card.rest .day-title h2 {
  color: #758278;
}

.day-count {
  flex-shrink: 0;
  padding: 5px 11px;
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 11.5px;
  font-weight: 800;
}

.day-card.rest .day-count {
  background: #e2e6df;
  color: #758278;
}

.day-side {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

.day-progress {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 92px;
}

.day-progress > span {
  color: var(--brand);
  font-size: 10.5px;
  font-weight: 800;
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.mini-progress {
  width: 92px;
  height: 5px;
  overflow: hidden;
  border-radius: 999px;
  background: #e8eee3;
}

.mini-progress i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--brand);
  transition: width 0.22s ease;
}

.item-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 16px 0 0;
  padding: 0;
  list-style: none;
}

.item-row {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  min-width: 0;
  padding: 13px 15px;
  border: 1px solid #edf0e9;
  border-radius: 15px;
  background: var(--surface-soft);
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease;
}

.item-row.done {
  border-color: #dbe9cf;
  background: #f6faef;
}

.item-row.pending {
  background: #fafcf6;
}

.item-check {
  display: flex;
  flex-shrink: 0;
  padding-top: 2px;
}

.item-check input {
  width: 18px;
  height: 18px;
  margin: 0;
  accent-color: var(--brand);
  cursor: pointer;
}

.item-check input:disabled {
  cursor: wait;
  opacity: 0.55;
}

.item-content {
  flex: 1;
  min-width: 0;
}

.item-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px 14px;
  flex-wrap: wrap;
}

.item-head strong {
  min-width: 0;
  font-size: 14.5px;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.item-volume {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 13px;
  font-weight: 800;
  white-space: nowrap;
}

.item-meta {
  margin-top: 4px;
  color: var(--muted);
  font-size: 11.5px;
  display: flex;
  align-items: center;
  gap: 10px;
}

.how-btn {
  padding: 2px 9px;
  border: 1px solid rgba(23, 105, 74, 0.28);
  border-radius: 999px;
  background: rgba(23, 105, 74, 0.06);
  color: var(--brand-deep);
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease;
}

.how-btn:hover {
  background: rgba(23, 105, 74, 0.14);
}

/* ---------- 动作说明弹层 ---------- */
.exercise-mask {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(12, 24, 18, 0.46);
  backdrop-filter: blur(2px);
}

.exercise-sheet {
  width: min(520px, 100%);
  max-height: min(78vh, 640px);
  display: flex;
  flex-direction: column;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 24px 60px rgba(9, 24, 16, 0.28);
  overflow: hidden;
}

.exercise-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 22px 14px;
  border-bottom: 1px solid #eef1ec;
}

.exercise-head h2 {
  margin: 0;
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.exercise-sub {
  margin: 5px 0 0;
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
}

.exercise-close {
  flex-shrink: 0;
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 50%;
  background: #f2f5f1;
  color: var(--ink-3);
  font-size: 13px;
  cursor: pointer;
}

.exercise-body {
  padding: 16px 22px 20px;
  overflow-y: auto;
}

.exercise-body h3 {
  margin: 16px 0 8px;
  font-size: 13px;
  font-weight: 800;
  color: var(--brand-deep);
}

.exercise-body h3:first-child {
  margin-top: 2px;
}

.exercise-body ol,
.exercise-body ul {
  margin: 0;
  padding-left: 20px;
  display: grid;
  gap: 7px;
}

.exercise-body li {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ink-2);
}

.exercise-mistakes li {
  color: #9a3d2f;
}

.exercise-footnote {
  margin: 18px 0 0;
  padding-top: 12px;
  border-top: 1px dashed #e4e9e2;
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.6;
}

@media (max-width: 640px) {
  .exercise-mask {
    align-items: flex-end;
    padding: 0;
  }

  .exercise-sheet {
    width: 100%;
    max-height: 84vh;
    border-radius: 18px 18px 0 0;
  }
}

.item-note {
  margin: 7px 0 0;
  color: var(--ink-3);
  font-size: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.spinner-dark {
  border-color: rgba(23, 105, 74, 0.18);
  border-top-color: var(--brand);
}

@media (max-width: 800px) {
  .plan-topbar {
    padding: 0 16px;
  }

  .plan-main {
    width: calc(100% - 32px);
    padding-top: 24px;
  }

  .plan-title h1 {
    max-width: 36vw;
  }
}

@media (max-width: 640px) {
  .plan-topbar {
    min-height: 68px;
    gap: 10px;
  }

  .back-btn {
    width: 38px;
    padding: 0;
    justify-content: center;
  }

  .back-text {
    display: none;
  }

  .plan-title h1 {
    max-width: 38vw;
    font-size: 16px;
  }

  .plan-title p {
    display: none;
  }

  .title-line .tag {
    max-width: 86px;
    padding: 3px 9px;
    font-size: 10.5px;
  }

  .plan-summary {
    align-items: flex-start;
    flex-direction: column;
    gap: 16px;
    padding: 18px;
  }

  .summary-copy h2 {
    font-size: 23px;
  }

  .summary-progress {
    width: 100%;
    max-width: none;
    flex: 1 1 auto;
  }

  .summary-stats {
    width: 100%;
  }

  .summary-stats > div {
    flex: 1;
  }

  .day-card {
    padding: 17px 16px;
  }

  .day-side {
    width: 100%;
    justify-content: flex-start;
  }

  .day-progress > span {
    text-align: left;
  }

  .empty-plan {
    margin-top: 24px;
    padding: 30px 20px;
  }

  .empty-plan h2 {
    font-size: 23px;
  }

  .load-error-card {
    margin-top: 24px;
    padding: 26px 20px;
  }
}
</style>
