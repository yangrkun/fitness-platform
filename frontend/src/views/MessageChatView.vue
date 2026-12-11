<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import UserAvatar from '../components/UserAvatar.vue'
import {
  getMessagesWith,
  getUserProfile,
  readDirectMessages,
  sendDirectMessage
} from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'
import { fxChatTime } from '../utils/time'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()

const partnerId = computed(() => Number(route.params.userId))
const partner = ref(null)
const messages = ref([])
const input = ref('')

const loading = ref(true)
const loadingMore = ref(false)
const hasMore = ref(false)
const sending = ref(false)
// 初始页面在顶部时也会触发 scroll，先别让它误触发「加载更早」
const ready = ref(false)

let pollTimer = null

const partnerName = computed(
  () => partner.value?.nickname || partner.value?.username || '私信'
)

function parseTime(value) {
  const date = new Date(String(value || '').replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? 0 : date.getTime()
}

/** 连续消息间隔超过 5 分钟才显示一次时间。 */
function showTime(index) {
  if (index === 0) return true
  const previous = parseTime(messages.value[index - 1].create_time)
  const current = parseTime(messages.value[index].create_time)
  if (!previous || !current) return true
  return current - previous > 5 * 60 * 1000
}

function scrollToBottom() {
  window.scrollTo(0, document.documentElement.scrollHeight)
}

async function loadPartner() {
  try {
    partner.value = await getUserProfile(partnerId.value)
  } catch {
    partner.value = {
      id: partnerId.value,
      username: `用户 ${partnerId.value}`,
      nickname: `用户 ${partnerId.value}`,
      avatar: ''
    }
  }
}

/** 拉第一页历史：接口倒序，翻成时间正序后渲染。 */
async function loadHistory() {
  loading.value = true
  messages.value = []
  try {
    const data = await getMessagesWith(partnerId.value, { limit: 20 })
    messages.value = data.items.slice().reverse()
    hasMore.value = data.has_more
    readDirectMessages(partnerId.value).catch(() => {})
  } catch (error) {
    toast.error(error.message || '消息加载失败')
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (loadingMore.value || !hasMore.value || !messages.value.length) return
  loadingMore.value = true
  const beforeHeight = document.documentElement.scrollHeight
  const beforeTop = window.scrollY
  try {
    const data = await getMessagesWith(partnerId.value, {
      beforeId: messages.value[0].id,
      limit: 20
    })
    messages.value = [...data.items.slice().reverse(), ...messages.value]
    hasMore.value = data.has_more
    await nextTick()
    window.scrollTo(0, document.documentElement.scrollHeight - beforeHeight + beforeTop)
  } catch (error) {
    toast.error(error.message || '加载更多失败')
  } finally {
    loadingMore.value = false
  }
}

/** 轮询增量：用当前最大 id 当游标，只拉新消息；失败由调用方静默处理。 */
async function fetchIncrement() {
  if (!partner.value) return
  const known = new Set(messages.value.map((message) => message.id))
  const lastId = messages.value.length
    ? messages.value[messages.value.length - 1].id
    : null
  const data = await getMessagesWith(partnerId.value, {
    afterId: lastId,
    limit: 50
  })
  const fresh = data.items.filter((message) => !known.has(message.id)).reverse()
  if (!fresh.length) return

  const nearBottom =
    window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 120
  messages.value.push(...fresh)
  readDirectMessages(partnerId.value).catch(() => {})
  if (nearBottom) {
    await nextTick()
    scrollToBottom()
  }
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(() => {
    if (document.visibilityState !== 'visible') return
    fetchIncrement().catch(() => {})
  }, 3000)
}

function handleVisibility() {
  if (document.visibilityState === 'visible') {
    fetchIncrement().catch(() => {})
    startPolling()
  } else {
    stopPolling()
  }
}

function onScroll() {
  if (!ready.value || loading.value) return
  if (window.scrollY <= 24) loadMore()
}

async function send() {
  const content = input.value.trim()
  if (!content || sending.value) return
  sending.value = true
  try {
    const data = await sendDirectMessage({
      to_user_id: partnerId.value,
      content
    })
    messages.value.push({
      id: data.id,
      from_user_id: auth.userId,
      to_user_id: partnerId.value,
      content,
      is_read: false,
      create_time: data.create_time,
      is_mine: true
    })
    input.value = ''
    await nextTick()
    scrollToBottom()
  } catch (error) {
    toast.error(error.message || '发送失败，请稍后重试')
  } finally {
    sending.value = false
  }
}

function onComposeKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    send()
  }
}

function goBack(fallback) {
  // Vue Router 4 会在 history.state 里记录 back，有值说明有上一页
  if (window.history.state && window.history.state.back) {
    router.back()
  } else {
    // 直接打开聊天页时用 replace，避免再堆一条历史
    router.replace(fallback)
  }
}

async function start() {
  ready.value = false
  await Promise.all([loadPartner(), loadHistory()])
  // loading 结束后才真正渲染消息列表，此时再置底
  await nextTick()
  scrollToBottom()
  ready.value = true
}

onMounted(() => {
  start()
  startPolling()
  window.addEventListener('scroll', onScroll, { passive: true })
  document.addEventListener('visibilitychange', handleVisibility)
})

onUnmounted(() => {
  stopPolling()
  window.removeEventListener('scroll', onScroll)
  document.removeEventListener('visibilitychange', handleVisibility)
})

watch(partnerId, () => {
  start()
})
</script>

<template>
  <div class="message-chat-page">
    <header class="chat-top">
      <div class="container chat-head">
        <button class="icon-btn" type="button" aria-label="返回消息列表" @click="goBack('/messages')">
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
            <path d="M12 4 6 10l6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <UserAvatar
          :name="partnerName"
          :src="partner?.avatar || ''"
          :size="36"
        />
        <div class="chat-head-text">
          <router-link
            :to="{ name: 'user', params: { userId: partnerId } }"
            class="chat-name"
          >
            <strong>{{ partnerName }}</strong>
          </router-link>
          <span>私信</span>
        </div>
      </div>
    </header>

    <main class="container chat-main">
      <div v-if="loading" class="chat-skeleton">
        <div v-for="index in 4" :key="index" class="skeleton bubble-skeleton" />
      </div>

      <template v-else>
        <div class="history-status">
          <span v-if="loadingMore" class="spinner dark" />
          <span v-else-if="!hasMore && messages.length">没有更多了</span>
        </div>

        <div v-if="!messages.length" class="chat-empty">
          <p>还没有消息，打个招呼吧。</p>
        </div>

        <div
          v-for="(message, index) in messages"
          :key="message.id"
          class="message-block"
        >
          <p v-if="showTime(index)" class="message-time">
            {{ fxChatTime(message.create_time) }}
          </p>
          <div :class="['bubble-row', message.is_mine ? 'mine' : 'theirs']">
            <div class="bubble">{{ message.content }}</div>
          </div>
        </div>
      </template>
    </main>

    <div class="chat-compose">
      <div class="container compose-inner">
        <textarea
          v-model="input"
          class="compose-input"
          maxlength="500"
          rows="1"
          placeholder="说点什么…"
          @keydown="onComposeKeydown"
        />
        <button
          class="btn btn-primary btn-sm compose-send"
          type="button"
          :disabled="!input.trim() || sending"
          @click="send"
        >
          {{ sending ? '发送中' : '发送' }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.message-chat-page {
  min-height: 100vh;
  padding-bottom: 104px;
}

.chat-top {
  position: sticky;
  top: 0;
  z-index: 20;
  padding: 10px 0;
  border-bottom: 1px solid rgba(224, 231, 220, 0.9);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(14px);
}

.chat-head {
  display: flex;
  align-items: center;
  gap: 10px;
  width: min(680px, calc(100% - 32px));
}

.chat-head-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.chat-name {
  min-width: 0;
  color: inherit;
  text-decoration: none;
}

.chat-name:hover strong {
  color: var(--brand);
}

.chat-head-text strong {
  display: block;
  overflow: hidden;
  font-size: 14.5px;
  font-weight: 800;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-head-text span {
  color: var(--muted);
  font-size: 10.5px;
}

.chat-main {
  width: min(680px, calc(100% - 32px));
  padding-top: 14px;
}

.chat-skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.bubble-skeleton {
  width: 62%;
  height: 44px;
  border-radius: 16px;
}

.bubble-skeleton:nth-child(even) {
  align-self: flex-end;
}

.history-status {
  display: grid;
  place-items: center;
  min-height: 24px;
  margin-bottom: 8px;
  color: var(--muted);
  font-size: 11px;
}

.message-block {
  display: flex;
  flex-direction: column;
}

.message-time {
  margin: 12px 0 8px;
  color: #a3b0a7;
  font-size: 10.5px;
  text-align: center;
}

.bubble-row {
  display: flex;
  margin-bottom: 8px;
}

.bubble-row.mine {
  justify-content: flex-end;
}

.bubble-row.theirs {
  justify-content: flex-start;
}

.bubble {
  max-width: 78%;
  padding: 10px 13px;
  border-radius: 16px;
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.bubble-row.mine .bubble {
  border-bottom-right-radius: 5px;
  background: var(--brand);
  color: #ffffff;
}

.bubble-row.theirs .bubble {
  border: 1px solid var(--line);
  border-bottom-left-radius: 5px;
  background: #ffffff;
  color: var(--ink);
}

.chat-empty {
  padding: 48px 0;
  text-align: center;
}

.chat-empty p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
}

.chat-compose {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 30;
  padding: 10px 0 calc(12px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid rgba(224, 231, 220, 0.9);
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px);
}

.compose-inner {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  width: min(680px, calc(100% - 32px));
}

.compose-input {
  flex: 1;
  min-height: 40px;
  max-height: 110px;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface-soft);
  font-family: var(--font);
  font-size: 14px;
  line-height: 1.5;
  outline: none;
  resize: none;
}

.compose-input:focus {
  border-color: var(--brand);
  background: #ffffff;
  box-shadow: 0 0 0 4px rgba(23, 105, 74, 0.09);
}

.compose-send {
  flex-shrink: 0;
  margin-bottom: 1px;
}

@container (max-width: 640px) {
  .chat-head,
  .chat-main,
  .compose-inner {
    width: calc(100% - 24px);
  }
}
</style>
