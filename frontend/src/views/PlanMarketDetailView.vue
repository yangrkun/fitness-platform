<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ExerciseSheet from '../components/ExerciseSheet.vue'
import UserAvatar from '../components/UserAvatar.vue'
import {
  copyPlan,
  getExercises,
  getMyPlans,
  getPlanMarketDetail,
  listProjects
} from '../api'
import { useToast } from '../composables/useToast'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const detail = ref(null)
const loading = ref(true)
const loadError = ref('')

const openDays = ref(new Set())

const exerciseLib = ref([])
const activeExercise = ref(null)

const pickerOpen = ref(false)
const pickerLoading = ref(false)
const projects = ref([])
const copying = ref(false)
const selectedProjectId = ref(null)

const selectedProject = computed(
  () => projects.value.find((project) => project.id === selectedProjectId.value) || null
)

const planId = computed(() => Number(route.params.planId))

async function loadDetail() {
  loading.value = true
  loadError.value = ''
  try {
    detail.value = await getPlanMarketDetail(planId.value)
  } catch (error) {
    loadError.value = error.message || '方案加载失败，请稍后重试'
    toast.error(loadError.value)
  } finally {
    loading.value = false
  }
}

function toggleDay(index) {
  const next = new Set(openDays.value)
  if (next.has(index)) {
    next.delete(index)
  } else {
    next.add(index)
  }
  openDays.value = next
}

function isOpen(index) {
  return openDays.value.has(index)
}

function goBack() {
  // 必须弹出历史，不能 push：push 会在栈里再压一层广场，
  // 导致「详情 → 广场 → 返回又回到详情」的死循环
  const back = window.history.state?.back
  if (typeof back === 'string' && back.startsWith('/coach')) {
    router.back()
  } else {
    router.replace({ name: 'coach', query: { tab: 'market' } })
  }
}

/* ---------- 动作说明（与 PlanView 相同的匹配规则） ---------- */
function normalizeName(value) {
  return String(value || '').trim().toLowerCase().replace(/\s+/g, '')
}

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
  const item = exerciseDetail(name)
  if (!item) {
    toast.error('这个动作暂时没有收录说明')
    return
  }
  activeExercise.value = item
}

async function loadExercises() {
  try {
    exerciseLib.value = await getExercises()
  } catch {
    exerciseLib.value = []
  }
}

/* ---------- 解锁并复制 ---------- */
async function openPicker() {
  if (!detail.value) return
  pickerOpen.value = true
  pickerLoading.value = true
  selectedProjectId.value = null
  try {
    const [allProjects, mine] = await Promise.all([listProjects(), getMyPlans()])
    const usedProjectIds = new Set(
      mine.items
        .filter((plan) => String(plan.week_start) === String(detail.value.week_start))
        .map((plan) => plan.project_id)
    )
    projects.value = allProjects.filter((project) => !usedProjectIds.has(project.id))
    if (projects.value.length) {
      selectedProjectId.value = projects.value[0].id
    }
  } catch (error) {
    toast.error(error.message || '项目列表加载失败')
  } finally {
    pickerLoading.value = false
  }
}

function closePicker() {
  if (!copying.value) {
    pickerOpen.value = false
  }
}

async function confirmCopy() {
  if (!selectedProjectId.value || copying.value) return
  copying.value = true
  try {
    await copyPlan(detail.value.id, { project_id: selectedProjectId.value })
    const projectName = selectedProject.value?.project_name || '项目'
    toast.success(`已复制到「${projectName}」`)
    pickerOpen.value = false
    router.push({
      name: 'plan',
      params: { projectId: selectedProjectId.value },
      query: { week_start: detail.value.week_start }
    })
  } catch (error) {
    if (error.code === 409 || error.status === 409) {
      toast.error('该项目这一周已经有计划了，换一个项目试试')
    } else {
      toast.error(error.message || '复制失败，请稍后重试')
    }
  } finally {
    copying.value = false
  }
}

onMounted(() => {
  loadDetail()
  loadExercises()
})
</script>

<template>
  <div class="market-detail-page">
    <header class="detail-top">
      <div class="container">
        <button class="back-btn" type="button" aria-label="返回" @click="goBack">←</button>
      </div>
    </header>

    <main v-if="loading" class="container detail-main">
      <div class="skeleton detail-hero-skeleton" />
      <div v-for="index in 3" :key="index" class="skeleton day-skeleton" />
    </main>

    <main v-else-if="loadError" class="container detail-main">
      <section class="error-panel">
        <h2>方案打不开</h2>
        <p>{{ loadError }}</p>
        <button class="btn btn-ghost btn-sm" type="button" @click="goBack">返回方案广场</button>
      </section>
    </main>

    <template v-else-if="detail">
      <main class="container detail-main">
        <section class="detail-hero">
          <p class="eyebrow">PLAN PLAZA</p>
          <h1>{{ detail.title }}</h1>
          <p v-if="detail.summary" class="detail-summary">{{ detail.summary }}</p>

          <div class="detail-meta">
            <div class="detail-author">
              <UserAvatar
                :name="detail.author_nickname"
                :src="detail.author_avatar"
                :size="34"
              />
              <span>{{ detail.author_nickname }}</span>
            </div>
          </div>
        </section>

        <section class="day-list">
          <article v-for="day in detail.days" :key="day.day_index" class="day-card">
            <button class="day-head" type="button" @click="toggleDay(day.day_index)">
              <div class="day-title">
                <strong>{{ day.day_label }}</strong>
                <span>{{ day.is_rest ? '休息日' : day.focus }}</span>
              </div>
              <svg
                class="chev"
                :class="{ open: isOpen(day.day_index) }"
                viewBox="0 0 16 16"
                fill="none"
                aria-hidden="true"
              >
                <path d="m4 6 4 4 4-4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
              </svg>
            </button>

            <ul v-if="!day.is_rest && isOpen(day.day_index)" class="item-list">
              <li v-for="(item, index) in day.items" :key="index" class="item-row">
                <button
                  class="item-name"
                  type="button"
                  :class="{ clickable: exerciseDetail(item.exercise) }"
                  @click="openExercise(item.exercise)"
                >
                  {{ item.exercise }}
                </button>
                <span class="item-volume">{{ item.sets }} 组 × {{ item.reps }}</span>
                <span class="item-rest">间歇 {{ item.rest_seconds }}s</span>
              </li>
            </ul>
          </article>
        </section>
      </main>

      <div class="detail-actions">
        <div class="container">
          <button v-if="detail.is_mine" class="btn btn-ghost btn-block" type="button" disabled>
            这是你发布的
          </button>
          <button v-else class="btn btn-primary btn-block" type="button" @click="openPicker">
            复制到我的项目
          </button>
        </div>
      </div>

      <ExerciseSheet :exercise="activeExercise" @close="activeExercise = null" />

      <Teleport to="body">
        <div v-if="pickerOpen" class="overlay" @click.self="closePicker">
          <div class="modal" role="dialog" aria-modal="true" aria-label="选择项目">
            <header class="modal-head">
              <div>
                <p class="eyebrow">ADD TO PROJECT</p>
                <h2>选择项目</h2>
                <p class="modal-sub">已有本周计划的项目已自动排除。</p>
              </div>
              <button class="icon-btn" type="button" aria-label="关闭" @click="closePicker">✕</button>
            </header>

            <div class="modal-body">
              <div v-if="pickerLoading" class="picker-loading">
                <span class="spinner dark" />
                <span>加载中…</span>
              </div>

              <div v-else-if="projects.length" class="project-options">
                <button
                  v-for="project in projects"
                  :key="project.id"
                  type="button"
                  :class="['project-option', { selected: selectedProjectId === project.id }]"
                  @click="selectedProjectId = project.id"
                >
                  <span class="project-radio" />
                  <span class="project-text">
                    <strong>{{ project.project_name }}</strong>
                    <small>{{ project.goal }}</small>
                  </span>
                </button>
              </div>

              <div v-else class="picker-empty">
                没有可用的项目：先新建一个项目，或该项目这一周已经有计划了。
              </div>
            </div>

            <footer class="modal-foot">
              <button class="btn btn-ghost" type="button" :disabled="copying" @click="closePicker">
                取消
              </button>
              <button
                class="btn btn-primary"
                type="button"
                :disabled="!selectedProjectId || copying"
                @click="confirmCopy"
              >
                {{ copying ? '复制中…' : '确认加入' }}
              </button>
            </footer>
          </div>
        </div>
      </Teleport>
    </template>
  </div>
</template>

<style scoped>
.market-detail-page {
  min-height: 100vh;
  padding-bottom: 108px;
}

.detail-top {
  padding: 18px 0 0;
}

.back-btn {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border: 1px solid var(--line);
  border-radius: 50%;
  background: #ffffff;
  color: var(--ink-2);
  font-size: 17px;
  box-shadow: var(--shadow-sm);
  cursor: pointer;
}

.detail-main {
  width: min(680px, calc(100% - 32px));
}

.detail-hero {
  padding: 22px 0 18px;
}

.detail-hero h1 {
  margin: 6px 0 0;
  font-size: 27px;
  letter-spacing: -0.035em;
}

.detail-summary {
  margin: 10px 0 0;
  color: var(--ink-3);
  font-size: 14px;
  line-height: 1.7;
}

.detail-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 18px;
}

.detail-author {
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 700;
}

.day-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.day-card {
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.day-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  width: 100%;
  padding: 15px 18px;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.day-title {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.day-title strong {
  font-size: 14.5px;
}

.day-title span {
  overflow: hidden;
  color: var(--muted);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chev {
  flex-shrink: 0;
  width: 18px;
  height: 18px;
  color: var(--muted);
  transition: transform 0.18s ease;
}

.chev.open {
  transform: rotate(180deg);
}

.item-list {
  margin: 0;
  padding: 4px 18px 14px;
  list-style: none;
  border-top: 1px dashed var(--line);
}

.item-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 0;
  border-bottom: 1px solid #f1f4ee;
}

.item-row:last-child {
  border-bottom: none;
}

.item-name {
  flex: 1;
  min-width: 0;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--ink);
  font-size: 13.5px;
  font-weight: 700;
  text-align: left;
}

.item-name.clickable {
  color: var(--brand);
  text-decoration: underline;
  text-decoration-style: dotted;
  text-underline-offset: 3px;
  cursor: pointer;
}

.item-volume,
.item-rest {
  flex-shrink: 0;
  color: var(--ink-3);
  font-size: 11.5px;
}

.detail-actions {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 30;
  padding: 12px 0 calc(14px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid rgba(224, 231, 220, 0.9);
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px);
}

.detail-actions .container {
  width: min(680px, calc(100% - 32px));
}

.detail-hero-skeleton {
  height: 180px;
  margin-top: 22px;
  border-radius: 22px;
}

.day-skeleton {
  height: 64px;
  margin-top: 10px;
  border-radius: 18px;
}

.error-panel {
  margin-top: 48px;
  padding: 0 20px;
  text-align: center;
}

.error-panel h2 {
  margin: 0 0 8px;
  font-size: 20px;
}

.error-panel p {
  margin: 0 0 18px;
  color: var(--muted);
  font-size: 13px;
}

/* ---------- 项目选择弹窗 ---------- */
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(8, 24, 16, 0.52);
  backdrop-filter: blur(6px);
}

.modal {
  display: flex;
  flex-direction: column;
  width: min(500px, 100%);
  max-height: 92vh;
  overflow: hidden;
  border-radius: 26px;
  background: #ffffff;
  box-shadow: 0 30px 80px rgba(8, 24, 16, 0.3);
}

.modal-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  padding: 24px 24px 0;
}

.modal-head h2 {
  margin: 0 0 6px;
  font-size: 22px;
  letter-spacing: -0.03em;
}

.modal-sub {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.modal-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 24px 22px;
}

.modal-foot {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 16px 24px 20px;
  border-top: 1px solid var(--line);
  background: var(--surface-soft);
}

.picker-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 26px 0;
  color: var(--muted);
  font-size: 13px;
}

.project-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.project-option {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 13px 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface-soft);
  text-align: left;
  cursor: pointer;
}

.project-option.selected {
  border-color: var(--brand);
  background: var(--brand-soft);
}

.project-radio {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  border: 1.5px solid var(--line-strong);
  border-radius: 50%;
  background: #ffffff;
}

.project-option.selected .project-radio {
  border-color: var(--brand);
}

.project-option.selected .project-radio::after {
  content: '';
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--brand);
}

.project-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.project-text strong {
  overflow: hidden;
  font-size: 14px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-text small {
  color: var(--muted);
  font-size: 11.5px;
}

.picker-empty {
  padding: 26px 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
  text-align: center;
}

@container (max-width: 640px) {
  .detail-hero h1 {
    font-size: 23px;
  }

  .overlay {
    align-items: flex-end;
    padding: 12px;
  }

  .modal {
    max-height: 92vh;
    border-radius: 24px;
  }
}
</style>
