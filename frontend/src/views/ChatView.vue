<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DOMPurify from 'dompurify'
import { marked } from 'marked'

import { getChatHistory, getLlmStats, getProject } from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

marked.use({ breaks: true, gfm: true })

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()

const project = ref(null)
const messages = ref([])
const pending = ref(null)
const loadingHistory = ref(true)
const loadingMore = ref(false)
const hasMoreHistory = ref(false)
const historyError = ref('')
const sending = ref(false)
const input = ref(typeof route.query.q === 'string' ? route.query.q : '')
const sidebarOpen = ref(false)
const scrollEl = ref(null)
const inputEl = ref(null)
const llmStats = ref(null)

let activeController = null
let activeRequestId = 0
let deltaBuffer = ''
let flushHandle = null

const projectId = computed(() => Number(route.params.projectId))
const userInitial = computed(() => (auth.username || '我').slice(0, 1).toUpperCase())
const canSend = computed(() => Boolean(input.value.trim()) && !sending.value && Boolean(project.value))

const quickPrompts = [
  {
    label: '生成一周训练计划',
    text: '请根据我的档案，制定一份未来一周的训练计划，包含每次训练的动作、组数、次数和休息时间。'
  },
  {
    label: '生成饮食方案',
    text: '请根据我的档案和饮食忌口，制定一份一日三餐的饮食方案，并说明大致热量与蛋白质安排。'
  },
  {
    label: '训练安全注意事项',
    text: '请结合我的伤病情况，告诉我训练中最需要注意的安全事项和动作禁忌。'
  }
]

function renderMarkdown(content) {
  const html = marked.parse(content || '')
  return DOMPurify.sanitize(typeof html === 'string' ? html : '')
}

function formatTime(value) {
  if (!value) return ''
  const normalized = value.includes('T') ? value : value.replace(' ', 'T')
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
}

function formatDuration(ms) {
  const value = Number(ms)
  if (!Number.isFinite(value) || value <= 0) return ''
  return value >= 1000 ? `${(value / 1000).toFixed(1)}s` : `${Math.round(value)}ms`
}

function formatTokens(count) {
  const value = Number(count)
  if (!Number.isFinite(value) || value <= 0) return '0'
  return value >= 1000 ? `${(value / 1000).toFixed(1)}k` : String(Math.round(value))
}

function formatNum(value) {
  if (value === null || value === undefined || value === '') return '—'
  const number = Number(value)
  if (Number.isNaN(number)) return '—'
  return Number.isInteger(number) ? String(number) : number.toFixed(1)
}

function scrollNow() {
  const element = scrollEl.value
  if (element) {
    element.scrollTop = element.scrollHeight
  }
}

async function scrollToBottom() {
  await nextTick()
  scrollNow()
}

function normalizeMessage(message) {
  return {
    ...message,
    references: Array.isArray(message.references) ? message.references : [],
    referencesOpen: false
  }
}

async function loadAll() {
  loadingHistory.value = true
  historyError.value = ''
  try {
    const [detail, history] = await Promise.all([
      getProject(projectId.value),
      getChatHistory(projectId.value)
    ])
    project.value = detail
    messages.value = history.items.map(normalizeMessage)
    hasMoreHistory.value = history.has_more
  } catch (error) {
    historyError.value = error.message
    if (error.message.includes('项目不存在') || error.message.includes('无权')) {
      toast.error(error.message)
      router.replace({ name: 'projects' })
    }
  } finally {
    loadingHistory.value = false
  }

  // 等消息真正渲染后再滚到底部，避免只滚到骨架屏高度。
  if (!historyError.value) {
    await scrollToBottom()
  }
}

// 继续往更早翻页；插到列表前面后要把滚动位置补回去，否则视野会跳。
async function loadOlder() {
  if (loadingMore.value || !hasMoreHistory.value) return

  const oldest = messages.value.find((message) => typeof message.id === 'number')
  if (!oldest) {
    hasMoreHistory.value = false
    return
  }

  const element = scrollEl.value
  const prevHeight = element ? element.scrollHeight : 0
  const prevTop = element ? element.scrollTop : 0

  loadingMore.value = true
  try {
    const page = await getChatHistory(projectId.value, { beforeId: oldest.id })
    const older = page.items.map(normalizeMessage)
    if (older.length) {
      messages.value = [...older, ...messages.value]
    }
    hasMoreHistory.value = page.has_more
  } catch (error) {
    toast.error(error.message || '加载更早的消息失败')
  } finally {
    loadingMore.value = false
    await nextTick()
    if (element) {
      element.scrollTop = element.scrollHeight - prevHeight + prevTop
    }
  }
}

async function loadStats() {
  try {
    llmStats.value = await getLlmStats(7)
  } catch {
    // 统计只是锦上添花，失败不打扰用户
    llmStats.value = null
  }
}

onMounted(loadAll)
onMounted(loadStats)

onBeforeUnmount(() => {
  activeRequestId += 1
  activeController?.abort()
  activeController = null
  clearDeltaBuffer()
})

function resizeInput() {
  const element = inputEl.value
  if (!element) return
  element.style.height = 'auto'
  element.style.height = `${Math.min(element.scrollHeight, 160)}px`
}

watch(input, () => nextTick(resizeInput))

function clearDeltaBuffer() {
  deltaBuffer = ''
  if (flushHandle !== null) {
    window.clearTimeout(flushHandle)
    flushHandle = null
  }
}

function queueDelta(text, requestId) {
  if (requestId !== activeRequestId || !pending.value) return
  deltaBuffer += text
  if (flushHandle !== null) return

  // 用短定时器合帧，既保证逐块渲染，也避免每个 token 都触发 Markdown 重排。
  flushHandle = window.setTimeout(() => {
    flushHandle = null
    if (!pending.value || requestId !== activeRequestId) {
      deltaBuffer = ''
      return
    }
    if (deltaBuffer) {
      pending.value.assistantContent += deltaBuffer
      deltaBuffer = ''
    }
    scrollNow()
  }, 40)
}

function cleanupPending(restoreInput) {
  const current = pending.value
  pending.value = null
  clearDeltaBuffer()
  sending.value = false
  if (restoreInput && current) {
    input.value = current.userContent
    nextTick(resizeInput)
  }
}

function handleUnauthorized() {
  activeRequestId += 1
  activeController?.abort()
  activeController = null
  cleanupPending(false)
  localStorage.removeItem('fitness_token')
  localStorage.removeItem('fitness_username')
  window.location.href = '/login'
}

function applyDone(content, references, requestId, usage) {
  if (requestId !== activeRequestId) return
  const current = pending.value
  if (!current) return

  clearDeltaBuffer()
  const now = new Date().toISOString()
  const stamp = Date.now()
  const safeReferences = Array.isArray(references) ? references : []
  messages.value.push(
    {
      id: `local-user-${stamp}`,
      role: 'user',
      content: current.userContent,
      references: [],
      referencesOpen: false,
      create_time: now
    },
    {
      id: `local-ai-${stamp}`,
      role: 'assistant',
      content,
      references: safeReferences,
      referencesOpen: false,
      create_time: now,
      usage: usage || null
    }
  )
  pending.value = null
  sending.value = false
  scrollToBottom()
  loadStats()
}

function toggleReferences(message) {
  message.referencesOpen = !message.referencesOpen
}

function formatReferenceScore(score) {
  const value = Number(score)
  return Number.isFinite(value) ? Math.round(value * 100) : 0
}

function cleanReferenceSnippet(snippet) {
  return String(snippet || '')
    .replace(/\r\n/g, '\n')
    .replace(/^[ \t]*#{1,6}[ \t]*/gm, '')
    .replace(/^[ \t]*>[ \t]?/gm, '')
    .replace(/^[ \t]*-[ \t]+/gm, '')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{2,}/g, '\n')
    .trim()
}

function snippetPreview(snippet) {
  const text = cleanReferenceSnippet(snippet)
  return text.length > 100 ? `${text.slice(0, 100)}…` : text
}

function processFrame(frame, requestId) {
  if (requestId !== activeRequestId) return true

  for (const rawLine of frame.split('\n')) {
    if (!rawLine.startsWith('data:')) continue
    const payload = rawLine.slice(5).trimStart()
    if (!payload) continue

    let event
    try {
      event = JSON.parse(payload)
    } catch {
      throw new Error('流式响应解析失败，本条未保存')
    }

    if (!event || typeof event !== 'object') {
      throw new Error('流式响应格式异常，本条未保存')
    }
    if (requestId !== activeRequestId) return true

    if (event.type === 'delta') {
      if (typeof event.content === 'string' && event.content) {
        queueDelta(event.content, requestId)
      }
    } else if (event.type === 'done') {
      if (typeof event.ai_content !== 'string' || !event.ai_content) {
        throw new Error('流式响应缺少完整内容，本条未保存')
      }
      applyDone(event.ai_content, event.references, requestId, event.usage)
      return true
    } else if (event.type === 'error') {
      throw new Error(event.msg || '生成失败，请稍后重试')
    }
  }

  return false
}

async function consumeStream(response, requestId) {
  if (!response.body) {
    throw new Error('浏览器不支持流式响应')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8', { stream: true })
  let buffer = ''
  let finished = false

  try {
    while (!finished) {
      const { value, done } = await reader.read()
      if (done) break
      if (requestId !== activeRequestId) return

      // 按协议用空行切帧；CRLF 兼容不能影响 JSON 内的转义换行。
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')

      let boundary
      while ((boundary = buffer.indexOf('\n\n')) !== -1) {
        const frame = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        if (processFrame(frame, requestId)) {
          finished = true
          break
        }
      }
    }

    if (requestId !== activeRequestId) return

    if (!finished) {
      buffer += decoder.decode()
      if (buffer.trim() && processFrame(buffer, requestId)) {
        finished = true
      }
    }

    if (requestId !== activeRequestId) return
    if (!finished) {
      throw new Error('连接中断，本条未保存')
    }
  } finally {
    try {
      await reader.cancel()
    } catch {
      // 客户端主动 abort 时取消 reader 可能再次抛错，忽略即可。
    }
  }
}

async function send(contentOverride) {
  const content = String(contentOverride ?? input.value).trim()
  if (!content || sending.value || !project.value) return

  const token = localStorage.getItem('fitness_token')
  if (!token) {
    window.location.href = '/login'
    return
  }

  const requestId = ++activeRequestId
  sending.value = true
  input.value = ''
  await nextTick()
  resizeInput()

  pending.value = {
    userContent: content,
    assistantContent: ''
  }
  await nextTick()
  scrollNow()

  const controller = new AbortController()
  activeController = controller

  try {
    const response = await fetch(`${API_BASE}/chat/send`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`
      },
      body: JSON.stringify({
        project_id: project.value.id,
        user_message: content,
        stream: true
      }),
      signal: controller.signal
    })

    if (response.status === 401) {
      handleUnauthorized()
      return
    }

    const contentType = (response.headers.get('content-type') || '').toLowerCase()
    if (!response.ok || !contentType.includes('text/event-stream')) {
      let payload = null
      try {
        payload = await response.json()
      } catch {
        // 非 JSON 错误体时使用 HTTP 状态兜底。
      }
      if (payload?.code === 401) {
        handleUnauthorized()
        return
      }
      throw new Error(payload?.msg || `请求失败（HTTP ${response.status}）`)
    }

    await consumeStream(response, requestId)
  } catch (error) {
    if (requestId !== activeRequestId) return
    if (error.name === 'AbortError') return
    cleanupPending(true)
    toast.error(error.message || '请求失败，请稍后重试')
  } finally {
    if (requestId === activeRequestId) {
      activeController = null
      sending.value = false
      nextTick(() => inputEl.value?.focus())
    }
  }
}

function stopGeneration() {
  if (!sending.value) return

  activeRequestId += 1
  activeController?.abort()
  activeController = null
  cleanupPending(true)
  toast.success('已停止，本条不会保存')
}

function onKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    send()
  }
}

function goBack() {
  router.push({ name: 'home' })
}
</script>

<template>
  <div class="chat-page">
    <header class="chat-topbar">
      <button class="icon-btn back-btn" type="button" aria-label="返回首页" @click="goBack">
        <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
          <path d="M11.5 4 6 10l5.5 6M6.4 10h8.4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <span class="back-text">首页</span>
      </button>

      <div class="chat-title">
        <div class="title-line">
          <h1>{{ project?.project_name || '加载中…' }}</h1>
          <span v-if="project" class="tag">{{ project.goal }}</span>
        </div>
        <p>专属 AI 私人教练 · 项目上下文独立</p>
      </div>

      <div class="topbar-spacer" />

      <button class="btn btn-ghost btn-sm mobile-profile" type="button" @click="sidebarOpen = true">
        项目档案
      </button>

      <div v-if="llmStats" class="llm-badge desktop-only" title="最近 7 天的模型调用统计">
        今日 {{ llmStats.today.calls }} 次 · {{ formatTokens(llmStats.today.total_tokens) }} tokens
      </div>

      <div class="coach-status desktop-only">
        <span class="live-dot" />
        AI 教练
      </div>
    </header>

    <div class="chat-body">
      <aside :class="['profile-panel', { open: sidebarOpen }]">
        <button class="icon-btn close-drawer" type="button" aria-label="关闭档案" @click="sidebarOpen = false">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
            <path d="m3.5 3.5 9 9m0-9-9 9" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
          </svg>
        </button>

        <template v-if="project">
          <div class="profile-head">
            <span class="avatar big project-avatar">
              <svg width="23" height="23" viewBox="0 0 24 24" fill="none">
                <path
                  d="M5 9v6M8 7v10M16 7v10M19 9v6M8 12h8"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                />
              </svg>
            </span>
            <div class="profile-head-text">
              <h3>{{ project.project_name }}</h3>
              <p>{{ project.goal }}</p>
            </div>
          </div>

          <div class="profile-grid">
            <div class="stat">
              <span>身高</span>
              <strong>{{ formatNum(project.height) }}<em>cm</em></strong>
            </div>
            <div class="stat">
              <span>体重</span>
              <strong>{{ formatNum(project.weight) }}<em>kg</em></strong>
            </div>
            <div class="stat">
              <span>年龄</span>
              <strong>{{ project.age }}<em>岁</em></strong>
            </div>
            <div class="stat">
              <span>每周训练</span>
              <strong>{{ project.week_train_days }}<em>天</em></strong>
            </div>
          </div>

          <dl class="profile-list">
            <div>
              <dt>健身基础</dt>
              <dd>{{ project.fit_level }} · {{ project.gender }}</dd>
            </div>
            <div>
              <dt>伤病情况</dt>
              <dd>{{ project.injury || '无' }}</dd>
            </div>
            <div>
              <dt>可用器械</dt>
              <dd>{{ project.equipment || '无' }}</dd>
            </div>
            <div>
              <dt>饮食忌口</dt>
              <dd>{{ project.diet_taboo || '无' }}</dd>
            </div>
          </dl>

          <div class="disclaimer-card">
            <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
              <path d="M10 6.2v4.4m0 3v.1" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
              <circle cx="10" cy="10" r="7.2" stroke="currentColor" stroke-width="1.4" />
            </svg>
            <p>AI 生成内容仅供参考，不能替代医生或专业营养师；身体出现刺痛请立即停止训练。</p>
          </div>
        </template>

        <div v-else class="profile-skeleton">
          <div class="skeleton profile-skeleton-head" />
          <div class="skeleton profile-skeleton-block" />
          <div class="skeleton profile-skeleton-block" />
        </div>
      </aside>

      <div v-if="sidebarOpen" class="drawer-mask" @click="sidebarOpen = false" />

      <section class="chat-panel">
        <div ref="scrollEl" class="message-scroll">
          <div class="chat-inner">
            <div class="safety-banner">
              <span class="safety-icon">
                <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
                  <path d="M10 2.8 3.8 5.4v4.1c0 3.6 2.6 6.5 6.2 7.7 3.6-1.2 6.2-4.1 6.2-7.7V5.4L10 2.8Z" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" />
                  <path d="m7.4 9.8 1.8 1.8 3.4-3.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
              </span>
              <p>
                <strong>安全提示</strong>
                AI 生成内容仅作参考，不能替代医生或专业营养师；身体出现刺痛请立即停止训练。
              </p>
            </div>

            <div v-if="loadingHistory" class="history-skeleton" aria-hidden="true">
              <div class="skeleton-line skeleton short" />
              <div class="skeleton-line skeleton long" />
              <div class="skeleton-line skeleton medium" />
            </div>

            <div v-else-if="historyError" class="load-error">
              <p>{{ historyError }}</p>
              <button class="btn btn-ghost btn-sm" type="button" @click="loadAll">重新加载</button>
            </div>

            <template v-else>
              <div v-if="hasMoreHistory" class="load-more">
                <button
                  class="btn btn-ghost btn-sm"
                  type="button"
                  :disabled="loadingMore"
                  @click="loadOlder"
                >
                  {{ loadingMore ? '加载中…' : '加载更早的消息' }}
                </button>
              </div>

              <div
                v-for="message in messages"
                :key="message.id"
                :class="['message', message.role]"
              >
                <div class="msg-avatar">{{ message.role === 'assistant' ? 'AI' : userInitial }}</div>
                <div class="bubble">
                  <div class="msg-meta">
                    {{ message.role === 'assistant' ? 'AI 教练' : '我' }}
                    <template v-if="message.create_time"> · {{ formatTime(message.create_time) }}</template>
                  </div>
                  <div
                    v-if="message.role === 'assistant'"
                    class="markdown"
                    v-html="renderMarkdown(message.content)"
                  />
                  <div v-else class="plain">{{ message.content }}</div>

                  <div v-if="message.role === 'assistant' && message.usage" class="msg-usage">
                    {{ formatDuration(message.usage.duration_ms) }} ·
                    {{ formatTokens(message.usage.total_tokens) }} tokens
                    <span v-if="message.usage.estimated">（估算）</span>
                  </div>

                  <div
                    v-if="message.role === 'assistant' && message.references?.length"
                    class="references"
                  >
                    <button
                      class="references-toggle"
                      type="button"
                      :aria-expanded="message.referencesOpen"
                      @click="toggleReferences(message)"
                    >
                      <span>参考依据 · {{ message.references.length }} 条</span>
                      <svg
                        :class="['references-caret', { open: message.referencesOpen }]"
                        width="11"
                        height="11"
                        viewBox="0 0 12 12"
                        fill="none"
                        aria-hidden="true"
                      >
                        <path d="m2.5 4.2 3.5 3.6 3.5-3.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                      </svg>
                    </button>

                    <div v-if="message.referencesOpen" class="references-panel">
                      <div
                        v-for="(reference, index) in message.references"
                        :key="`${message.id}-reference-${index}`"
                        class="reference-item"
                      >
                        <div class="reference-meta">
                          <span class="reference-index">#{{ index + 1 }}</span>
                          <span class="reference-source">{{ reference.source }}</span>
                          <span class="reference-score">
                            {{ formatReferenceScore(reference.score) }}%
                          </span>
                        </div>
                        <p class="reference-snippet">{{ snippetPreview(reference.snippet) }}</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <template v-if="pending">
                <div class="message user pending">
                  <div class="msg-avatar">{{ userInitial }}</div>
                  <div class="bubble">
                    <div class="msg-meta">我 · 正在发送</div>
                    <div class="plain">{{ pending.userContent }}</div>
                  </div>
                </div>

                <div class="message assistant pending">
                  <div class="msg-avatar">AI</div>
                  <div class="bubble" :class="{ 'thinking-bubble': !pending.assistantContent }">
                    <div class="msg-meta">AI 教练 · 正在生成</div>
                    <div
                      v-if="pending.assistantContent"
                      class="markdown"
                      v-html="renderMarkdown(pending.assistantContent)"
                    />
                    <div v-else class="thinking" aria-label="AI 正在思考">
                      <span>正在思考…</span>
                      <i /><i /><i />
                    </div>
                  </div>
                </div>
              </template>
            </template>
          </div>
        </div>

        <div class="composer-wrap">
          <div class="quick-actions">
            <button
              v-for="prompt in quickPrompts"
              :key="prompt.label"
              type="button"
              :disabled="sending || !project"
              @click="send(prompt.text)"
            >
              <span class="spark">✦</span>
              {{ prompt.label }}
            </button>
          </div>

          <form class="composer" @submit.prevent="send()">
            <textarea
              ref="inputEl"
              v-model="input"
              rows="1"
              maxlength="4000"
              :placeholder="project ? '说说你的目标，例如：本周想怎么练' : '项目加载中…'"
              :disabled="!project"
              @keydown="onKeydown"
            />
            <button v-if="sending" class="stop-btn" type="button" @click="stopGeneration">
              <span class="stop-square" />
              停止
            </button>
            <button class="send-btn" type="submit" :disabled="!canSend" aria-label="发送消息">
              <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
                <path d="M10 15.5v-11M5.2 9.2 10 4.4l4.8 4.8" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
          </form>

          <p class="composer-hint">Enter 发送 · Shift + Enter 换行 · AI 生成内容仅供参考</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.chat-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
  height: 100dvh;
  overflow: hidden;
}

.chat-topbar {
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 14px;
  flex-shrink: 0;
  height: 76px;
  padding: 0 24px;
  border-bottom: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.82);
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

.chat-title {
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

.chat-title h1 {
  max-width: 46vw;
  margin: 0;
  overflow: hidden;
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.02em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-title p {
  margin: 2px 0 0;
  color: var(--muted);
  font-size: 11.5px;
}

.topbar-spacer {
  flex: 1;
}

.mobile-profile {
  display: none;
}

.llm-badge {
  padding: 6px 11px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  color: var(--muted);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.coach-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  color: var(--ink-3);
  font-size: 12px;
  font-weight: 700;
}

.live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #25a06a;
  box-shadow: 0 0 0 4px rgba(37, 160, 106, 0.12);
}

.chat-body {
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr);
  flex: 1;
  min-height: 0;
}

/* ---------- 档案侧栏 ---------- */
.profile-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 26px 22px;
  overflow-y: auto;
  border-right: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.52);
}

.close-drawer {
  display: none;
}

.profile-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding-bottom: 20px;
  border-bottom: 1px solid var(--line);
}

.avatar.big {
  width: 46px;
  height: 46px;
  border-radius: 15px;
  font-size: 17px;
}

.project-avatar {
  color: var(--brand-deep);
}

.profile-head-text {
  min-width: 0;
}

.profile-head-text h3 {
  margin: 0 0 3px;
  overflow: hidden;
  font-size: 15px;
  letter-spacing: -0.015em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.profile-head-text p {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

.profile-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 9px;
  margin: 20px 0;
}

.stat {
  padding: 12px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #ffffff;
}

.stat span {
  display: block;
  margin-bottom: 4px;
  color: var(--muted);
  font-size: 10.5px;
}

.stat strong {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.stat em {
  margin-left: 2px;
  color: var(--muted);
  font-size: 10.5px;
  font-style: normal;
  font-weight: 600;
}

.profile-list {
  display: grid;
  gap: 15px;
  margin: 4px 0 0;
}

.profile-list dt {
  margin-bottom: 4px;
  color: var(--muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.profile-list dd {
  margin: 0;
  color: var(--ink-2);
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.disclaimer-card {
  display: flex;
  gap: 9px;
  margin-top: 24px;
  padding: 13px;
  border: 1px solid #e4efc4;
  border-radius: 15px;
  background: #f8fbe9;
  color: #5f6f43;
}

.disclaimer-card svg {
  flex-shrink: 0;
  margin-top: 1px;
}

.disclaimer-card p {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.65;
}

.profile-skeleton {
  display: grid;
  gap: 16px;
}

.profile-skeleton-head {
  width: 100%;
  height: 58px;
  border-radius: 16px;
}

.profile-skeleton-block {
  width: 100%;
  height: 120px;
  border-radius: 16px;
}

/* ---------- 聊天区 ---------- */
.chat-panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: rgba(244, 246, 240, 0.6);
}

.message-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 26px 28px 8px;
}

.chat-inner {
  display: flex;
  flex-direction: column;
  gap: 20px;
  width: min(840px, 100%);
  margin: 0 auto;
}

.safety-banner {
  display: flex;
  gap: 10px;
  padding: 12px 15px;
  border: 1px solid #e6edcf;
  border-radius: 16px;
  background: #fbfcef;
  color: #6b744f;
}

.safety-icon {
  display: grid;
  place-items: center;
  width: 27px;
  height: 27px;
  flex-shrink: 0;
  border-radius: 9px;
  background: #f1f6d9;
  color: #71822f;
}

.safety-banner p {
  margin: 0;
  font-size: 12px;
  line-height: 1.65;
}

.safety-banner strong {
  margin-right: 6px;
  color: #5d6b2d;
}

.load-more {
  display: flex;
  justify-content: center;
  padding: 2px 0 4px;
}

.load-more button {
  border: 1px solid var(--line);
  background: #ffffff;
  color: var(--muted);
  font-size: 12px;
}

.load-more button:hover:not(:disabled) {
  border-color: rgba(23, 105, 74, 0.28);
  color: var(--brand-deep);
}

.history-skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
}

.skeleton-line {
  height: 12px;
  border-radius: 999px;
}

.skeleton-line.short {
  width: 30%;
}

.skeleton-line.long {
  width: 88%;
}

.skeleton-line.medium {
  width: 62%;
}

.load-error {
  padding: 28px;
  border: 1px dashed var(--line-strong);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.6);
  text-align: center;
}

.load-error p {
  margin: 0 0 14px;
  color: var(--danger);
  font-size: 13px;
}

.message {
  display: flex;
  align-items: flex-start;
  gap: 11px;
}

.message.user {
  flex-direction: row-reverse;
}

.msg-avatar {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 11px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.message.assistant .msg-avatar {
  background: var(--ink);
  color: var(--lime);
}

.message.user .msg-avatar {
  background: var(--lime-soft);
  color: var(--brand-deep);
}

.bubble {
  max-width: min(680px, 86%);
  padding: 14px 18px;
  border: 1px solid var(--line);
  border-radius: 18px;
  border-top-left-radius: 6px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.message.user .bubble {
  border-color: var(--brand);
  border-radius: 18px;
  border-top-right-radius: 6px;
  background: var(--brand);
  color: #ffffff;
}

.msg-meta {
  margin-bottom: 7px;
  color: var(--muted);
  font-size: 10.5px;
  letter-spacing: 0.02em;
}

.message.user .msg-meta {
  color: rgba(255, 255, 255, 0.64);
  text-align: right;
}

.plain {
  font-size: 14.5px;
  line-height: 1.72;
  white-space: pre-wrap;
  word-break: break-word;
}

.message.user .plain {
  color: #ffffff;
}

.msg-usage {
  margin-top: 7px;
  color: #93a39a;
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.01em;
}

.references {
  margin-top: 11px;
  padding-top: 8px;
  border-top: 1px dashed #e1e9e5;
}

.references-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 0;
  border: 0;
  background: transparent;
  color: #6f8591;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.01em;
  line-height: 1.4;
}

.references-toggle:hover {
  color: #456e80;
}

.references-toggle:focus-visible {
  outline: 2px solid rgba(64, 108, 128, 0.3);
  outline-offset: 2px;
  border-radius: 4px;
}

.references-caret {
  flex-shrink: 0;
  transition: transform 0.18s ease;
}

.references-caret.open {
  transform: rotate(180deg);
}

.references-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid #e1e9ed;
  border-radius: 12px;
  background: #f6f9fb;
}

.reference-item {
  min-width: 0;
}

.reference-item + .reference-item {
  padding-top: 8px;
  border-top: 1px solid #e6edf1;
}

.reference-meta {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  color: #758b97;
  font-size: 10.5px;
}

.reference-index {
  flex-shrink: 0;
  color: #8aa0aa;
  font-weight: 700;
}

.reference-source {
  min-width: 0;
  overflow: hidden;
  color: #617c89;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.reference-score {
  flex-shrink: 0;
  margin-left: auto;
  color: #4f7a8d;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.reference-snippet {
  margin: 4px 0 0;
  color: #607985;
  font-size: 11.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
  word-break: break-word;
}

.typing {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 17px 20px;
}

.typing span {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--muted);
  animation: typing-bounce 1.2s infinite ease-in-out;
}

.typing span:nth-child(2) {
  animation-delay: 0.15s;
}

.typing span:nth-child(3) {
  animation-delay: 0.3s;
}

.thinking {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 3px 0;
  color: var(--muted);
  font-size: 13.5px;
}

.thinking span {
  white-space: nowrap;
}

.thinking i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--muted);
  animation: typing-bounce 1.2s infinite ease-in-out;
}

.thinking i:nth-of-type(2) {
  animation-delay: 0.15s;
}

.thinking i:nth-of-type(3) {
  animation-delay: 0.3s;
}

.thinking-bubble {
  min-width: 170px;
}

@keyframes typing-bounce {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.45;
  }
  30% {
    transform: translateY(-4px);
    opacity: 1;
  }
}

/* ---------- 输入区 ---------- */
.composer-wrap {
  flex-shrink: 0;
  padding: 10px 28px 18px;
  background: linear-gradient(180deg, rgba(244, 246, 240, 0) 0%, var(--bg) 34%);
}

.quick-actions,
.composer,
.composer-hint {
  width: min(840px, 100%);
  margin-right: auto;
  margin-left: auto;
}

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.quick-actions button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  color: var(--ink-3);
  font-size: 12px;
  font-weight: 600;
  transition:
    border-color 0.18s ease,
    color 0.18s ease,
    background-color 0.18s ease;
}

.quick-actions button:hover:not(:disabled) {
  border-color: rgba(23, 105, 74, 0.28);
  background: var(--lime-soft);
  color: var(--brand-deep);
}

.quick-actions button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.spark {
  color: var(--brand);
  font-size: 11px;
}

.composer {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 9px 9px 9px 18px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease;
}

.composer:focus-within {
  border-color: var(--brand);
  box-shadow: 0 0 0 4px rgba(23, 105, 74, 0.08);
}

.composer textarea {
  flex: 1;
  min-height: 26px;
  max-height: 160px;
  padding: 10px 0;
  overflow-y: auto;
  border: none;
  outline: none;
  background: transparent;
  font-size: 14.5px;
  line-height: 1.55;
  resize: none;
}

.composer textarea::placeholder {
  color: #9aa8a0;
}

.composer textarea:disabled {
  cursor: not-allowed;
}

.stop-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 44px;
  flex-shrink: 0;
  padding: 0 14px;
  border: 1px solid #efcfca;
  border-radius: 999px;
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 13px;
  font-weight: 700;
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease;
}

.stop-btn:hover {
  background: #f6ddd8;
  border-color: #e3b7b0;
}

.stop-btn:focus-visible {
  outline: 3px solid rgba(196, 71, 58, 0.24);
  outline-offset: 2px;
}

.stop-square {
  width: 9px;
  height: 9px;
  border-radius: 2px;
  background: currentColor;
}

.send-btn {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  border: none;
  border-radius: 50%;
  background: var(--brand);
  color: #ffffff;
  transition:
    background-color 0.18s ease,
    transform 0.18s ease;
}

.send-btn:hover:not(:disabled) {
  background: var(--brand-deep);
  transform: translateY(-1px);
}

.send-btn:disabled {
  opacity: 0.32;
  cursor: not-allowed;
}

.composer-hint {
  margin-top: 9px;
  margin-bottom: 0;
  color: var(--muted);
  font-size: 10.5px;
  text-align: center;
}

.drawer-mask {
  display: none;
}

@container (max-width: 980px) {
  .chat-body {
    grid-template-columns: 1fr;
  }

  .profile-panel {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 70;
    width: min(326px, 88vw);
    padding-top: 22px;
    background: #ffffff;
    box-shadow: 24px 0 60px rgba(8, 24, 16, 0.22);
    transform: translateX(-104%);
    transition: transform 0.28s cubic-bezier(0.22, 0.8, 0.3, 1);
  }

  .profile-panel.open {
    transform: translateX(0);
  }

  .close-drawer {
    display: grid;
    align-self: flex-end;
    margin-bottom: 8px;
  }

  .drawer-mask {
    position: fixed;
    inset: 0;
    z-index: 65;
    display: block;
    background: rgba(8, 24, 16, 0.42);
    backdrop-filter: blur(2px);
  }

  .mobile-profile {
    display: inline-flex;
  }

  .desktop-only {
    display: none;
  }

  .message-scroll {
    padding: 20px 16px 8px;
  }

  .composer-wrap {
    padding: 8px 12px 12px;
  }

  .bubble {
    max-width: 88%;
  }
}

@container (max-width: 640px) {
  .chat-topbar {
    height: 68px;
    padding: 0 14px;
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

  .chat-title h1 {
    max-width: 42vw;
    font-size: 16px;
  }

  .chat-title p {
    display: none;
  }

  .title-line .tag {
    padding: 3px 9px;
    font-size: 10.5px;
  }

  .message-scroll {
    padding-top: 16px;
  }

  .safety-banner {
    padding: 10px 12px;
  }

  .bubble {
    max-width: 86%;
    padding: 12px 14px;
  }

  .quick-actions {
    gap: 6px;
    flex-wrap: nowrap;
    overflow-x: auto;
    scrollbar-width: none;
    -webkit-overflow-scrolling: touch;
  }

  .quick-actions::-webkit-scrollbar {
    display: none;
  }

  .quick-actions button {
    flex: 0 0 auto;
    padding: 7px 11px;
    font-size: 11px;
    white-space: nowrap;
  }

  .composer-wrap {
    padding: 8px 12px 12px;
  }

  .composer textarea {
    min-height: 44px;
  }

  .stop-btn {
    padding: 0 11px;
    font-size: 12px;
  }

  .composer-hint {
    display: none;
  }
}
</style>
