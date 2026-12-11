<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import PageHeader from '../components/PageHeader.vue'
import UserAvatar from '../components/UserAvatar.vue'
import { getMessageConversations } from '../api'
import http from '../api/http'
import { useToast } from '../composables/useToast'
import { fxConversationTime } from '../utils/time'

const router = useRouter()
const toast = useToast()

const conversations = ref([])
const loading = ref(true)
const loadFailed = ref(false)

const searchKeyword = ref('')
const searchResults = ref([])
const searching = ref(false)
const searchActive = computed(() => searchKeyword.value.trim().length > 0)

let pollTimer = null
let searchTimer = null
let searchSeq = 0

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

function onSearchInput() {
  clearTimeout(searchTimer)
  const keyword = searchKeyword.value.trim()
  if (!keyword) {
    searchSeq += 1
    searching.value = false
    searchResults.value = []
    return
  }
  searchTimer = setTimeout(() => runSearch(keyword), 300)
}

async function runSearch(keyword) {
  const seq = ++searchSeq
  searching.value = true
  try {
    const res = await http.get('/user/search', {
      params: { keyword, limit: 20 }
    })
    if (seq !== searchSeq) return
    searchResults.value = res.data.data.items || []
  } catch (error) {
    if (seq === searchSeq) {
      toast.error(error.message || '搜索失败，请稍后重试')
    }
  } finally {
    if (seq === searchSeq) searching.value = false
  }
}

function goBack(fallback) {
  // Vue Router 4 会在 history.state 里记录 back，有值说明有上一页
  if (window.history.state && window.history.state.back) {
    router.back()
  } else {
    // 直接打开消息列表时用 replace，避免再堆一条历史
    router.replace(fallback)
  }
}

onMounted(() => {
  load()
  startPolling()
  document.addEventListener('visibilitychange', handleVisibility)
})

onUnmounted(() => {
  stopPolling()
  clearTimeout(searchTimer)
  document.removeEventListener('visibilitychange', handleVisibility)
})
</script>

<template>
  <div class="messages-page">
    <PageHeader title="消息" eyebrow="MESSAGES" />

    <main class="container messages-main">
      <div class="search-wrap">
        <input
          v-model="searchKeyword"
          class="search-input"
          type="search"
          maxlength="20"
          placeholder="搜索昵称或 ID"
          @input="onSearchInput"
        />
      </div>

      <div v-if="searchActive" class="search-results">
        <p v-if="searching" class="search-status">搜索中…</p>
        <p v-else-if="!searchResults.length" class="search-status">没有找到这个用户</p>
        <div v-else class="search-list">
          <router-link
            v-for="user in searchResults"
            :key="user.id"
            :to="{ name: 'message', params: { userId: user.id } }"
            class="search-item"
          >
            <UserAvatar :name="user.nickname" :src="user.avatar" :size="44" />
            <div class="search-body">
              <div class="search-line">
                <strong>{{ user.nickname }}</strong>
                <span>@{{ user.username }}</span>
              </div>
              <p>{{ user.bio || '这个人很神秘，还没有简介' }}</p>
            </div>
            <span class="search-action">发消息</span>
          </router-link>
        </div>
      </div>

      <template v-else>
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
              <strong :class="{ unread: item.unread_count > 0 }">{{ item.nickname }}</strong>
              <time>{{ fxConversationTime(item.last_time) }}</time>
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
        <p>去社区找个人聊聊</p>
        <router-link class="btn btn-primary btn-sm" :to="{ name: 'community' }">
          去社区
        </router-link>
      </section>

      <section v-else class="empty-conversations">
        <div class="empty-art">✉</div>
        <h2>会话加载失败</h2>
        <p>检查一下网络，然后再试一次</p>
        <button class="btn btn-ghost btn-sm" type="button" @click="load()">重新加载</button>
      </section>
      </template>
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

.search-wrap {
  margin-bottom: 14px;
}

.search-input {
  width: 100%;
  padding: 11px 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #ffffff;
  color: var(--color-text);
  font-size: 13.5px;
  outline: none;
  box-shadow: var(--shadow-card);
}

.search-input:focus {
  border-color: var(--brand);
}

.search-status {
  padding: 30px 0;
  color: var(--muted);
  font-size: 13px;
  text-align: center;
}

.search-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.search-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
  color: inherit;
  text-decoration: none;
}

.search-body {
  flex: 1;
  min-width: 0;
}

.search-line {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.search-line strong {
  overflow: hidden;
  font-size: 14px;
  font-weight: 800;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.search-line span {
  flex-shrink: 0;
  color: var(--muted);
  font-size: 11.5px;
}

.search-body p {
  margin: 4px 0 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.search-action {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 12px;
  font-weight: 800;
}

.skeleton-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.conversation-skeleton {
  height: 72px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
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
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  color: inherit;
  box-shadow: var(--shadow-card);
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
  font-weight: 800;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-line strong.unread {
  font-weight: 900;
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

@container (max-width: 640px) {
  .messages-main {
    width: calc(100% - 24px);
  }
}
</style>
