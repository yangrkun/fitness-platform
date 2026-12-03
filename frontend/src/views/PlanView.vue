<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import { generatePlan, getCurrentPlan, getProject } from '../api'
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

const projectId = computed(() => Number(route.params.projectId))
const trainingDays = computed(() =>
  plan.value ? plan.value.days.filter((day) => !day.is_rest).length : 0
)
const totalItems = computed(() =>
  plan.value
    ? plan.value.days.reduce((total, day) => total + day.items.length, 0)
    : 0
)

async function loadPage() {
  pageLoading.value = true
  loadError.value = ''
  try {
    const [detail, current] = await Promise.all([
      getProject(projectId.value),
      getCurrentPlan(projectId.value)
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

function goBack() {
  router.push({ name: 'projects' })
}

async function generate(weekStart) {
  if (generating.value || !project.value) return

  generating.value = true
  try {
    const payload = { project_id: projectId.value }
    if (weekStart) {
      payload.week_start = weekStart
    }
    const hadPlan = Boolean(plan.value)
    const data = await generatePlan(payload)
    plan.value = data
    toast.success(hadPlan ? '训练计划已更新' : '训练计划已生成')
  } catch (error) {
    toast.error(error.message || '生成失败，请稍后重试')
  } finally {
    generating.value = false
    confirmOpen.value = false
  }
}

function generateCurrentWeek() {
  if (generating.value || !project.value) return
  generate()
}

function requestRegenerate() {
  if (!plan.value || generating.value) return
  confirmOpen.value = true
}

function confirmRegenerate() {
  if (generating.value) return
  confirmOpen.value = false
  generate(plan.value?.week_start)
}

function cancelRegenerate() {
  if (generating.value) return
  confirmOpen.value = false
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
        <p>{{ plan ? `${plan.week_label} · 结构化周计划` : 'AI 生成的一周训练安排' }}</p>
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
                  <h2>{{ day.day_label }}</h2>
                  <p v-if="!day.is_rest">{{ day.focus }}</p>
                </div>
                <span class="day-count">
                  {{ day.is_rest ? '休息日' : `${day.items.length} 个动作` }}
                </span>
              </header>

              <ul v-if="!day.is_rest" class="item-list">
                <li v-for="item in day.items" :key="item.id" class="item-row">
                  <div class="item-head">
                    <strong>{{ item.exercise }}</strong>
                    <span class="item-volume">{{ item.sets }} 组 × {{ item.reps }}</span>
                  </div>
                  <div class="item-meta">休息 {{ item.rest_seconds }}s</div>
                  <p v-if="item.note" class="item-note">{{ item.note }}</p>
                </li>
              </ul>
            </article>
          </section>
        </template>
      </template>
    </main>

    <ConfirmDialog
      :open="confirmOpen"
      title="重新生成本周训练计划？"
      message="会替换本周现有计划，确定继续吗？"
      confirm-text="重新生成"
      @confirm="confirmRegenerate"
      @cancel="cancelRegenerate"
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

.item-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 16px 0 0;
  padding: 0;
  list-style: none;
}

.item-row {
  min-width: 0;
  padding: 13px 15px;
  border: 1px solid #edf0e9;
  border-radius: 15px;
  background: var(--surface-soft);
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

  .summary-stats {
    width: 100%;
  }

  .summary-stats > div {
    flex: 1;
  }

  .day-card {
    padding: 17px 16px;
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
