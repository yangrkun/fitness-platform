<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import ProjectFormModal from '../components/ProjectFormModal.vue'
import {
  createProject,
  deleteProject,
  getProject,
  listProjects,
  updateProject
} from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const LAST_PROJECT_KEY = 'fitness_last_project_id'

const projects = ref([])
const loading = ref(true)
const modalOpen = ref(false)
const editingProject = ref(null)
const submitting = ref(false)
const confirmOpen = ref(false)
const deletingProject = ref(null)
const deleting = ref(false)

const username = computed(() => auth.username || '训练者')
const userInitial = computed(() => username.value.slice(0, 1).toUpperCase())

function rememberProject(project) {
  if (project) localStorage.setItem(LAST_PROJECT_KEY, String(project.id))
}

async function loadProjects() {
  loading.value = true
  try {
    projects.value = await listProjects()
  } catch (error) {
    toast.error(error.message)
  } finally {
    loading.value = false
  }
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
      <section class="hero">
        <div class="hero-copy">
          <p class="eyebrow">MY PROJECTS</p>
          <h1>我的项目</h1>
          <p class="sub">
            每个项目拥有独立档案与对话记忆，切换项目即可切换教练上下文。
          </p>
        </div>
        <button class="btn btn-primary" type="button" @click="openCreate">
          <span class="plus">+</span>
          新建项目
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
        <button class="btn btn-primary" type="button" @click="openCreate">新建项目</button>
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
  padding-bottom: 32px;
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
  padding: 34px 0 24px;
}

.hero-copy {
  max-width: 640px;
}

.hero h1 {
  margin: 0 0 10px;
  font-size: clamp(30px, 4vw, 42px);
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
    background 0.18s ease,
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
    background 0.2s ease,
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
  margin: 48px auto 0;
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

@container (max-width: 720px) {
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
    gap: 20px;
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