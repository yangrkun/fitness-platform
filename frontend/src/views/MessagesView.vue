<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import UserAvatar from '../components/UserAvatar.vue'
import { getMessageConversations } from '../api'
import { useToast } from '../composables/useToast'
import { fxChatTime } from '../utils/time'

const router = useRouter()
const toast = useToast()

const conversations = ref([])
const loading = ref(true)
const loadFailed = ref(false)

let pollTimer = null

async function load({ silent = false } = {}) {
  if (!silent) {
    loading.value = true
    loadFailed.value = false
  }
  try {
    const data = await getMessageConversations()
    conversations.value = data.items
  } catch (error) {
    if (!silent) {
      loadFailed.value = true
      toast.error(error.message || '会话加载失败')
    }
  } finally {
    if (!silent) loading.value = false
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
    load({ silent: true })
  }, 3000)
}

function handleVisibility() {
  if (document.visibilityState === 'visible') {
    load({ silent: true })
    startPolling()
  } else {
    stopPolling()
  }
}

function back() {
  if (window.history.length > 1) router.back()
  else router.replace({ name: 'profile' })
}

onMounted(() => {
  load()
  startPolling()
  document.addEventListener('visibilitychange', handleVisibility)
})

onUnmounted(() => {
  stopPolling()
  document.removeEventListener('visibilitychange', handleVisibility)
})
</script>

<template>
  <div class="messages-page">
    <header class="messages-top">
      <div class="container messages-head">
        <button class="icon-btn" type="button" aria-label="返回" @click="back">
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
            <path d="M12 4 6 10l6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <h1>消息</h1>
        <span class="spacer" />
      </div>
    </header>

    <main class="container messages-main">
      <div v-if="loading" class="skeleton-list">
        <div v-for="index in 3" :key="index" class="skeleton conversation-skeleton" />
      </div>

      <div v-else-if="conversations.length" class="conversation-list">
        <router-link
          v-for="item in conversations"
          :key="item.user_id"
          :to="`/messages/${item.user_id}`"
          class="conversation-item"
        >
          <UserAvatar :name="item.nickname" :src="item.avatar" :size="48" />
          <div class="conversation-body">
            <div class="conversation-line">
              <strong>{{ item.nickname }}</strong>
              <time>{{ fxChatTime(item.last_time) }}</time>
            </div>
            <p class="last-message">{{ item.last_message || '还没有消息' }}</p>
          </div>
          <span v-if="item.unread_count > 0" class="unread-badge">
            {{ item.unread_count > 99 ? '99+' : item.unread_count }}
          </span>
        </router-link>
      </div>

      <section v-else-if="!loadFailed" class="empty-conversations">
        <div class="empty-art">✉</div>
        <h2>还没有私信</h2>
        <p>去别人的主页找他聊聊</p>
        <router-link class="btn btn-primary btn-sm" :to="{ name: 'community' }">
          去社区看看
        </router-link>
      </section>

      <section v-else class="empty-conversations">
        <div class="empty-art">✉</div>
        <h2>会话加载失败</h2>
        <p>检查一下网络，然后再试一次</p>
        <button class="btn btn-ghost btn-sm" type="button" @click="load()">重新加载</button>
      </section>
    </main>
  </div>
</template>

<style scoped>
.messages-page {
  min-height: 100vh;
  padding-bottom: 32px;
}

.messages-top {
  padding: 14px 0;
}

.messages-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.messages-head h1 {
  flex: 1;
  margin: 0;
  font-size: 17px;
  font-weight: 800;
}

.spacer {
  width: 34px;
}

.messages-main {
  width: min(640px, calc(100% - 32px));
}

.skeleton-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.conversation-skeleton {
  height: 72px;
  border: 1px solid var(--line);
  border-radius: 18px;
}

.conversation-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.conversation-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  color: inherit;
  box-shadow: var(--shadow-sm);
  text-decoration: none;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.conversation-item:hover {
  transform: translateY(-1px);
  box-shadow: 0 14px 32px rgba(19, 32, 25, 0.08);
}

.conversation-body {
  flex: 1;
  min-width: 0;
}

.conversation-line {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.conversation-line strong {
  overflow: hidden;
  font-size: 14.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-line time {
  flex-shrink: 0;
  color: var(--muted);
  font-size: 11px;
}

.last-message {
  margin: 5px 0 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.5;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.unread-badge {
  display: grid;
  place-items: center;
  flex-shrink: 0;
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

.empty-conversations {
  margin-top: 64px;
  padding: 0 20px;
  text-align: center;
}

.empty-art {
  display: grid;
  place-items: center;
  width: 74px;
  height: 74px;
  margin: 0 auto 18px;
  border-radius: 24px;
  background: var(--lime-soft);
  color: var(--brand);
  font-size: 30px;
}

.empty-conversations h2 {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.empty-conversations p {
  margin: 0 0 20px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

@media (max-width: 640px) {
  .messages-main {
    width: calc(100% - 24px);
  }
}
</style>
