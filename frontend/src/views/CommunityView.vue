<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import PostCard from '../components/PostCard.vue'
import PostComposer from '../components/PostComposer.vue'
import UserAvatar from '../components/UserAvatar.vue'
import { deletePost, getMyProfile, getPostFeed, likePost, unlikePost } from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const profile = ref(null)
const posts = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const hasMore = ref(false)
const composerOpen = ref(false)

const confirmOpen = ref(false)
const deletingPost = ref(null)
const deleting = ref(false)
const likingIds = ref(new Set())

const myName = computed(() => profile.value?.nickname || auth.username || '训练者')

async function loadFeed({ beforeId = null } = {}) {
  const data = await getPostFeed({ beforeId, limit: 20 })
  if (beforeId) {
    posts.value = [...posts.value, ...data.items]
  } else {
    posts.value = data.items
  }
  hasMore.value = data.has_more
}

async function load() {
  loading.value = true
  try {
    const [me] = await Promise.all([getMyProfile().catch(() => null), loadFeed()])
    profile.value = me
  } catch (error) {
    toast.error(error.message || '动态加载失败')
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (loadingMore.value || !posts.value.length) return
  loadingMore.value = true
  try {
    await loadFeed({ beforeId: posts.value[posts.value.length - 1].id })
  } catch (error) {
    toast.error(error.message || '加载失败')
  } finally {
    loadingMore.value = false
  }
}

async function toggleLike(post) {
  if (likingIds.value.has(post.id)) return
  const wasLiked = post.liked
  const before = post.like_count
  post.liked = !wasLiked
  post.like_count = Math.max(0, before + (wasLiked ? -1 : 1))
  likingIds.value.add(post.id)

  try {
    const data = wasLiked ? await unlikePost(post.id) : await likePost(post.id)
    post.liked = data.liked
    post.like_count = data.like_count
  } catch (error) {
    post.liked = wasLiked
    post.like_count = before
    toast.error(error.message || '操作失败')
  } finally {
    likingIds.value.delete(post.id)
  }
}

function openPost(post) {
  router.push({ name: 'post', params: { postId: post.id } })
}

function onPublished(post) {
  posts.value = [post, ...posts.value]
  if (profile.value) profile.value.post_count += 1
}

function askDelete(post) {
  deletingPost.value = post
  confirmOpen.value = true
}

async function confirmDelete() {
  if (!deletingPost.value) return
  deleting.value = true
  try {
    await deletePost(deletingPost.value.id)
    posts.value = posts.value.filter((item) => item.id !== deletingPost.value.id)
    if (profile.value) profile.value.post_count = Math.max(0, profile.value.post_count - 1)
    toast.success('已删除')
    confirmOpen.value = false
    deletingPost.value = null
  } catch (error) {
    toast.error(error.message || '删除失败')
  } finally {
    deleting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="community-page">
    <header class="community-top">
      <div class="container community-head">
        <div>
          <p class="eyebrow">COMMUNITY</p>
          <h1>社区</h1>
        </div>
        <button class="btn btn-primary btn-sm" type="button" @click="composerOpen = true">
          <span class="plus">+</span>
          发动态
        </button>
      </div>
    </header>

    <main class="container community-main">
      <button class="compose-entry" type="button" @click="composerOpen = true">
        <UserAvatar :name="myName" :src="profile?.avatar || ''" :size="38" />
        <span class="compose-placeholder">分享今天的训练、饮食或心情…</span>
        <span class="compose-action">发布</span>
      </button>

      <div v-if="loading" class="feed">
        <div v-for="index in 3" :key="index" class="skeleton post-skeleton" />
      </div>

      <template v-else>
        <div v-if="posts.length" class="feed">
          <PostCard
            v-for="post in posts"
            :key="post.id"
            :post="post"
            @like="toggleLike"
            @open="openPost"
            @delete="askDelete"
          />
          <div class="more">
            <button
              v-if="hasMore"
              class="btn btn-ghost btn-sm"
              type="button"
              :disabled="loadingMore"
              @click="loadMore"
            >
              <span v-if="loadingMore" class="spinner dark" />
              {{ loadingMore ? '加载中' : '加载更多' }}
            </button>
            <p v-else class="end">已经看到最后一条了</p>
          </div>
        </div>

        <section v-else class="empty-feed">
          <div class="empty-art">✳</div>
          <h2>还没有人发动态</h2>
          <p>训练完顺手记录一句，比什么都不留更有用。</p>
          <button class="btn btn-primary" type="button" @click="composerOpen = true">发第一条</button>
        </section>
      </template>
    </main>

    <PostComposer :open="composerOpen" @close="composerOpen = false" @published="onPublished" />

    <ConfirmDialog
      :open="confirmOpen"
      :loading="deleting"
      title="删除这条动态？"
      message="删除后，这条动态下的点赞和评论也会一并清除，且无法恢复。"
      @confirm="confirmDelete"
      @cancel="confirmOpen = false"
    />
  </div>
</template>

<style scoped>
.community-page {
  min-height: 100vh;
  padding-bottom: 24px;
}

.community-top {
  padding: 26px 0 14px;
}

.community-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
}

.community-head h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.035em;
}

.plus {
  font-size: 17px;
  font-weight: 500;
  line-height: 0;
}

.community-main {
  width: min(640px, calc(100% - 32px));
}

.compose-entry {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
  text-align: left;
}

.compose-placeholder {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: #93a097;
  font-size: 13.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.compose-action {
  padding: 6px 14px;
  border-radius: 999px;
  background: var(--brand-soft);
  color: var(--brand-deep);
  font-size: 12px;
  font-weight: 800;
}

.feed {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 14px;
}

.post-skeleton {
  height: 168px;
  border: 1px solid var(--line);
  border-radius: 22px;
}

.more {
  display: grid;
  place-items: center;
  padding: 10px 0 4px;
}

.more .spinner.dark {
  border-color: rgba(23, 105, 74, 0.2);
  border-top-color: var(--brand);
}

.end {
  margin: 0;
  color: var(--muted);
  font-size: 11.5px;
}

.empty-feed {
  margin-top: 40px;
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

.empty-feed h2 {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.empty-feed p {
  margin: 0 0 20px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

@media (max-width: 640px) {
  .community-top {
    padding-top: 20px;
  }

  .community-head h1 {
    font-size: 25px;
  }
}
</style>