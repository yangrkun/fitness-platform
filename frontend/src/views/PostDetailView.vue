<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import PostCard from '../components/PostCard.vue'
import UserAvatar from '../components/UserAvatar.vue'
import {
  addPostComment,
  deletePost,
  deletePostComment,
  getPostComments,
  getPostDetail,
  likePost,
  unlikePost
} from '../api'
import { useToast } from '../composables/useToast'

const route = useRoute()
const router = useRouter()
const toast = useToast()

const postId = computed(() => Number(route.params.postId))
const post = ref(null)
const comments = ref([])
const loading = ref(true)
const notFound = ref(false)
const hasMoreComments = ref(false)
const loadingComments = ref(false)

const draft = ref('')
const sending = ref(false)
const liking = ref(false)

// 回复目标：{ id: 根评论 id, nickname: 被回复人昵称 }
const replyTarget = ref(null)
const draftInput = ref(null)

const commentThreads = computed(() => {
  const roots = []
  const byId = new Map()
  comments.value
    .filter((item) => !item.parent_id)
    .forEach((item) => {
      const node = { ...item, children: [] }
      byId.set(item.id, node)
      roots.push(node)
    })
  comments.value
    .filter((item) => item.parent_id)
    .forEach((item) => {
      const parent = byId.get(item.parent_id)
      if (parent) parent.children.push(item)
      // 父评论已被删除时，把这条回复当成一条普通评论显示，不吞数据
      else roots.push({ ...item, parent_id: 0, children: [] })
    })
  return roots
})

function startReply(comment) {
  replyTarget.value = { id: comment.parent_id || comment.id, nickname: comment.author.nickname }
  draftInput.value?.focus()
}

function cancelReply() {
  replyTarget.value = null
}

const confirmOpen = ref(false)
const pendingDelete = ref(null) // { type: 'post' | 'comment', id }
const deleting = ref(false)

async function load() {
  loading.value = true
  try {
    const [detail, list] = await Promise.all([
      getPostDetail(postId.value),
      getPostComments(postId.value, { limit: 50 })
    ])
    post.value = detail
    comments.value = list.items
    hasMoreComments.value = list.has_more
  } catch (error) {
    notFound.value = true
    toast.error(error.message || '动态不存在')
  } finally {
    loading.value = false
  }
}

async function loadOlderComments() {
  if (loadingComments.value || !comments.value.length) return
  loadingComments.value = true
  try {
    const data = await getPostComments(postId.value, {
      beforeId: comments.value[0].id,
      limit: 50
    })
    comments.value = [...data.items, ...comments.value]
    hasMoreComments.value = data.has_more
  } catch (error) {
    toast.error(error.message || '评论加载失败')
  } finally {
    loadingComments.value = false
  }
}

async function toggleLike() {
  if (!post.value || liking.value) return
  liking.value = true
  const wasLiked = post.value.liked
  const before = post.value.like_count
  post.value.liked = !wasLiked
  post.value.like_count = Math.max(0, before + (wasLiked ? -1 : 1))
  try {
    const data = wasLiked ? await unlikePost(post.value.id) : await likePost(post.value.id)
    post.value.liked = data.liked
    post.value.like_count = data.like_count
  } catch (error) {
    post.value.liked = wasLiked
    post.value.like_count = before
    toast.error(error.message || '操作失败')
  } finally {
    liking.value = false
  }
}

async function sendComment() {
  const content = draft.value.trim()
  if (!content) return
  if (sending.value) return
  sending.value = true
  try {
    const comment = await addPostComment(
      post.value.id,
      content,
      replyTarget.value ? replyTarget.value.id : 0
    )
    comments.value = [...comments.value, comment]
    post.value.comment_count += 1
    draft.value = ''
    replyTarget.value = null
  } catch (error) {
    toast.error(error.message || '评论失败')
  } finally {
    sending.value = false
  }
}

function askDeletePost() {
  pendingDelete.value = { type: 'post', id: post.value.id }
  confirmOpen.value = true
}

function askDeleteComment(comment) {
  pendingDelete.value = { type: 'comment', id: comment.id }
  confirmOpen.value = true
}

async function confirmDelete() {
  if (!pendingDelete.value) return
  deleting.value = true
  try {
    if (pendingDelete.value.type === 'post') {
      await deletePost(pendingDelete.value.id)
      toast.success('已删除')
      router.replace({ name: 'community' })
      return
    }
    await deletePostComment(pendingDelete.value.id)
    comments.value = comments.value.filter((item) => item.id !== pendingDelete.value.id)
    post.value.comment_count = Math.max(0, post.value.comment_count - 1)
    toast.success('评论已删除')
    confirmOpen.value = false
    pendingDelete.value = null
  } catch (error) {
    toast.error(error.message || '删除失败')
  } finally {
    deleting.value = false
  }
}

function back() {
  if (window.history.length > 1) {
    router.back()
  } else {
    router.replace({ name: 'community' })
  }
}

onMounted(load)
</script>

<template>
  <div class="detail-page">
    <header class="detail-top">
      <div class="container detail-head">
        <button class="icon-btn" type="button" aria-label="返回" @click="back">
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
            <path d="M12 4 6 10l6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <h1>动态详情</h1>
        <span class="spacer" />
      </div>
    </header>

    <main class="container detail-main">
      <div v-if="loading" class="skeleton detail-skeleton" />

      <section v-else-if="notFound" class="missing">
        <h2>这条动态不在了</h2>
        <p>可能已被作者删除。</p>
        <router-link :to="{ name: 'community' }" class="btn btn-ghost btn-sm">回社区</router-link>
      </section>

      <template v-else>
        <PostCard
          :post="post"
          :detail-link="false"
          @like="toggleLike"
          @open="() => {}"
          @delete="askDeletePost"
        />

        <section class="comments">
          <header class="comments-head">
            <h2>评论 <span>{{ post.comment_count }}</span></h2>
          </header>

          <button
            v-if="hasMoreComments"
            class="btn btn-ghost btn-sm more-comments"
            type="button"
            :disabled="loadingComments"
            @click="loadOlderComments"
          >
            {{ loadingComments ? '加载中…' : '查看更早的评论' }}
          </button>

          <ul v-if="comments.length" class="comment-list">
            <li v-for="thread in commentThreads" :key="thread.id" class="comment-thread">
              <div class="comment">
                <router-link :to="{ name: 'user', params: { userId: thread.author.id } }">
                  <UserAvatar :name="thread.author.nickname" :src="thread.author.avatar" :size="32" />
                </router-link>
                <div class="comment-body">
                  <div class="comment-meta">
                    <router-link
                      :to="{ name: 'user', params: { userId: thread.author.id } }"
                      class="comment-nick"
                    >
                      {{ thread.author.nickname }}
                    </router-link>
                    <span class="comment-time">{{ (thread.create_time || '').slice(5, 16) }}</span>
                    <button class="comment-reply" type="button" @click="startReply(thread)">回复</button>
                    <button
                      v-if="thread.can_delete"
                      class="comment-del"
                      type="button"
                      @click="askDeleteComment(thread)"
                    >
                      删除
                    </button>
                  </div>
                  <p class="comment-text">{{ thread.content }}</p>
                </div>
              </div>

              <ul v-if="thread.children.length" class="comment-children">
                <li v-for="child in thread.children" :key="child.id" class="comment">
                  <router-link :to="{ name: 'user', params: { userId: child.author.id } }">
                    <UserAvatar :name="child.author.nickname" :src="child.author.avatar" :size="26" />
                  </router-link>
                  <div class="comment-body">
                    <div class="comment-meta">
                      <router-link
                        :to="{ name: 'user', params: { userId: child.author.id } }"
                        class="comment-nick"
                      >
                        {{ child.author.nickname }}
                      </router-link>
                      <span class="comment-time">{{ (child.create_time || '').slice(5, 16) }}</span>
                      <button class="comment-reply" type="button" @click="startReply(child)">回复</button>
                      <button
                        v-if="child.can_delete"
                        class="comment-del"
                        type="button"
                        @click="askDeleteComment(child)"
                      >
                        删除
                      </button>
                    </div>
                    <p class="comment-text">
                      <span v-if="child.reply_to_nickname" class="reply-to">回复 @{{ child.reply_to_nickname }}：</span>
                      {{ child.content }}
                    </p>
                  </div>
                </li>
              </ul>
            </li>
          </ul>
          <p v-else class="no-comment">还没有评论，来说两句。</p>
        </section>
      </template>
    </main>

    <form v-if="post" class="comment-bar" @submit.prevent="sendComment">
      <div class="container comment-bar-inner">
        <div v-if="replyTarget" class="reply-chip">
          <span>回复 @{{ replyTarget.nickname }}</span>
          <button type="button" aria-label="取消回复" @click="cancelReply">✕</button>
        </div>
        <div class="comment-bar-row">
          <input
            ref="draftInput"
            v-model="draft"
            class="input"
            type="text"
            maxlength="300"
            :placeholder="replyTarget ? `回复 @${replyTarget.nickname}…` : '写条评论…'"
            aria-label="评论内容"
          />
          <button class="btn btn-primary btn-sm" type="submit" :disabled="sending || !draft.trim()">
            <span v-if="sending" class="spinner" />
            {{ sending ? '发送中' : '发送' }}
          </button>
        </div>
      </div>
    </form>

    <ConfirmDialog
      :open="confirmOpen"
      :loading="deleting"
      :title="pendingDelete?.type === 'post' ? '删除这条动态？' : '删除这条评论？'"
      :message="
        pendingDelete?.type === 'post'
          ? '删除后，动态下的点赞和评论也会一并清除，且无法恢复。'
          : '删除后无法恢复。'
      "
      @confirm="confirmDelete"
      @cancel="confirmOpen = false"
    />
  </div>
</template>

<style scoped>
.detail-page {
  min-height: 100vh;
  padding-bottom: 96px;
}

.detail-top {
  padding: 14px 0;
}

.detail-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.detail-head h1 {
  flex: 1;
  margin: 0;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.spacer {
  width: 34px;
}

.detail-main {
  width: min(640px, calc(100% - 32px));
}

.detail-skeleton {
  height: 260px;
  border: 1px solid var(--line);
  border-radius: 22px;
}

.missing {
  padding: 60px 0;
  text-align: center;
}

.missing h2 {
  margin: 0 0 8px;
  font-size: 20px;
}

.missing p {
  margin: 0 0 18px;
  color: var(--muted);
  font-size: 13px;
}

.comments {
  margin-top: 18px;
}

.comments-head h2 {
  margin: 0 0 10px;
  font-size: 15px;
  font-weight: 800;
}

.comments-head h2 span {
  color: var(--muted);
  font-size: 12.5px;
  font-weight: 700;
}

.more-comments {
  width: 100%;
  margin-bottom: 6px;
}

.comment-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 0;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: #ffffff;
  list-style: none;
}

.comment {
  display: flex;
  gap: 10px;
}

.comment-body {
  flex: 1;
  min-width: 0;
}

.comment-meta {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.comment-nick {
  font-size: 12.5px;
  font-weight: 800;
  color: var(--ink-2);
}

.comment-time {
  color: #a3b0a7;
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}

.comment-del {
  margin-left: auto;
  padding: 0;
  border: none;
  background: transparent;
  color: #b3bdb5;
  font-size: 11px;
}

.comment-del:hover {
  color: var(--danger);
}

.comment-text {
  margin: 4px 0 0;
  color: var(--ink-2);
  font-size: 13.5px;
  line-height: 1.7;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.no-comment {
  margin: 0;
  padding: 26px;
  border: 1px dashed var(--line-strong);
  border-radius: 20px;
  color: var(--muted);
  font-size: 12.5px;
  text-align: center;
}

.comment-bar {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 30;
  padding: 10px 0 calc(10px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(12px);
}

.comment-bar-inner {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: min(640px, calc(100% - 32px));
}

.comment-bar-row {
  display: flex;
  gap: 8px;
}

.reply-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  align-self: flex-start;
  max-width: 100%;
  padding: 4px 8px 4px 10px;
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 11.5px;
  font-weight: 700;
}

.reply-chip button {
  padding: 0 2px;
  border: none;
  background: transparent;
  color: inherit;
  font-size: 11px;
  line-height: 1;
  opacity: 0.65;
}

.reply-chip button:hover {
  opacity: 1;
}

.comment-thread {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.comment-children {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0 0 0 12px;
  border-left: 2px solid var(--line);
  list-style: none;
}

.comment-reply {
  padding: 0;
  border: none;
  background: transparent;
  color: #9aa8a0;
  font-size: 11px;
}

.comment-reply:hover {
  color: var(--brand);
}

.comment-meta .comment-del {
  margin-left: 0;
}

.comment-meta {
  flex-wrap: wrap;
}

.comment-meta .comment-time + .comment-reply {
  margin-left: auto;
}

.reply-to {
  color: var(--brand);
  font-weight: 700;
}

.comment-bar-inner .input {
  flex: 1;
  padding: 10px 14px;
  border-radius: 999px;
  background: var(--surface-soft);
}
</style>