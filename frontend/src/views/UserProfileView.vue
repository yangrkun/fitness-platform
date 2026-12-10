<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import PostCard from '../components/PostCard.vue'
import UserAvatar from '../components/UserAvatar.vue'
import {
  deletePost,
  followUser,
  getPostFeed,
  getUserProfile,
  likePost,
  unfollowUser,
  updateMyProfile,
  uploadImage
} from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const toast = useToast()
const auth = useAuthStore()

const userId = computed(() => Number(route.params.userId))
const profile = ref(null)
const posts = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const hasMore = ref(false)
const notFound = ref(false)

const confirmOpen = ref(false)
const deletingPost = ref(null)
const deleting = ref(false)

const editOpen = ref(false)
const saving = ref(false)
const form = ref({ nickname: '', bio: '', avatar: '' })
const avatarUploading = ref(false)
const avatarInput = ref(null)
const followBusy = ref(false)

const myName = computed(() => profile.value?.nickname || '')

async function loadPosts({ beforeId = null } = {}) {
  const data = await getPostFeed({ userId: userId.value, beforeId, limit: 20 })
  posts.value = beforeId ? [...posts.value, ...data.items] : data.items
  hasMore.value = data.has_more
}

async function load() {
  loading.value = true
  notFound.value = false
  posts.value = []
  try {
    const [data] = await Promise.all([getUserProfile(userId.value), loadPosts()])
    profile.value = data
  } catch (error) {
    notFound.value = true
    profile.value = null
    toast.error(error.message || '主页加载失败')
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (loadingMore.value || !posts.value.length) return
  loadingMore.value = true
  try {
    await loadPosts({ beforeId: posts.value[posts.value.length - 1].id })
  } catch (error) {
    toast.error(error.message || '加载失败')
  } finally {
    loadingMore.value = false
  }
}

async function toggleFollow() {
  if (!profile.value || profile.value.is_me || followBusy.value) return
  const wasFollowing = profile.value.is_following
  followBusy.value = true
  try {
    const data = wasFollowing
      ? await unfollowUser(profile.value.id)
      : await followUser(profile.value.id)
    profile.value.is_following = !wasFollowing
    profile.value.follower_count = data.follower_count
  } catch (error) {
    toast.error(error.message || '操作失败')
  } finally {
    followBusy.value = false
  }
}

function openMessage() {
  if (!profile.value) return
  router.push(`/messages/${profile.value.id}`)
}

async function toggleLike(post) {
  const wasLiked = post.liked
  const before = post.like_count
  post.liked = !wasLiked
  post.like_count = Math.max(0, before + (wasLiked ? -1 : 1))
  try {
    const data = wasLiked ? await unlikePost(post.id) : await likePost(post.id)
    post.liked = data.liked
    post.like_count = data.like_count
    if (profile.value) {
      profile.value.like_received = Math.max(
        0,
        profile.value.like_received + (data.liked ? 1 : 0) - (wasLiked ? 1 : 0)
      )
    }
  } catch (error) {
    post.liked = wasLiked
    post.like_count = before
    toast.error(error.message || '操作失败')
  }
}

function openPost(post) {
  router.push({ name: 'post', params: { postId: post.id } })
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

function openEdit() {
  form.value = {
    nickname: profile.value.nickname,
    bio: profile.value.bio,
    avatar: profile.value.avatar
  }
  editOpen.value = true
}

async function onAvatarChange(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
    toast.error('仅支持 JPG / PNG / WEBP 图片')
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    toast.error('头像不能超过 5MB')
    return
  }
  avatarUploading.value = true
  try {
    const data = await uploadImage(file)
    form.value.avatar = data.url
  } catch (error) {
    toast.error(error.message || '头像上传失败')
  } finally {
    avatarUploading.value = false
  }
}

async function saveProfile() {
  const nickname = form.value.nickname.trim()
  if (!nickname) {
    toast.error('昵称不能为空')
    return
  }
  saving.value = true
  try {
    const data = await updateMyProfile({
      nickname,
      bio: form.value.bio.trim(),
      avatar: form.value.avatar
    })
    if (profile.value) {
      profile.value.nickname = data.nickname
      profile.value.bio = data.bio
      profile.value.avatar = data.avatar
    }
    editOpen.value = false
    toast.success('资料已更新')
  } catch (error) {
    toast.error(error.message || '保存失败')
  } finally {
    saving.value = false
  }
}

function back() {
  if (window.history.length > 1) router.back()
  else router.replace({ name: 'community' })
}

onMounted(load)
watch(() => route.params.userId, load)
</script>

<template>
  <div class="user-page">
    <header class="user-top">
      <div class="container user-head">
        <button class="icon-btn" type="button" aria-label="返回" @click="back">
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
            <path d="M12 4 6 10l6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <h1>个人主页</h1>
        <span class="spacer" />
      </div>
    </header>

    <main class="container user-main">
      <div v-if="loading" class="skeleton profile-skeleton" />

      <section v-else-if="notFound" class="missing">
        <h2>找不到这位训练者</h2>
        <p>账号可能已注销。</p>
        <router-link :to="{ name: 'community' }" class="btn btn-ghost btn-sm">回社区</router-link>
      </section>

      <template v-else-if="profile">
        <section class="hero-card">
          <div class="hero-top">
            <UserAvatar :name="myName" :src="profile.avatar" :size="72" />
            <div class="hero-id">
              <h2>{{ profile.nickname }}</h2>
              <p class="handle">
                @{{ profile.username }}
                <span v-if="profile.is_me" class="me-tag">我</span>
              </p>
            </div>
            <div v-if="!profile.is_me" class="follow-actions">
              <button
                :class="['btn', 'btn-sm', profile.is_following ? 'btn-ghost' : 'btn-primary']"
                type="button"
                :disabled="followBusy"
                @click="toggleFollow"
              >
                {{ profile.is_following ? '已关注' : '关注' }}
              </button>
              <button class="btn btn-ghost btn-sm" type="button" @click="openMessage">
                私信
              </button>
            </div>
            <button
              v-if="profile.is_me"
              class="btn btn-ghost btn-sm edit-btn"
              type="button"
              @click="openEdit"
            >
              编辑资料
            </button>
          </div>

          <p v-if="profile.bio" class="bio">{{ profile.bio }}</p>
          <p v-else class="bio muted">{{ profile.is_me ? '写一句简介，让别人知道你在练什么。' : '这个人很懒，还没写简介。' }}</p>

          <p class="social-line">
            关注 {{ profile.following_count }} · 粉丝 {{ profile.follower_count }} · 动态 {{ profile.post_count }}
          </p>
          <p class="joined">加入于 {{ profile.join_time }}</p>

          <div :class="['stats', { two: !profile.is_me }]">
            <div class="stat">
              <strong>{{ profile.post_count }}</strong>
              <span>动态</span>
            </div>
            <div class="stat">
              <strong>{{ profile.like_received }}</strong>
              <span>获赞</span>
            </div>
            <template v-if="profile.is_me">
              <div class="stat">
                <strong>{{ profile.week_checkins }}</strong>
                <span>本周打卡</span>
              </div>
              <div class="stat">
                <strong>{{ profile.project_count }}</strong>
                <span>训练项目</span>
              </div>
            </template>
          </div>
        </section>

        <section class="posts-head">
          <h2>{{ profile.is_me ? '我的动态' : 'TA 的动态' }}</h2>
          <span>{{ profile.post_count }} 条</span>
        </section>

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
              {{ loadingMore ? '加载中…' : '加载更多' }}
            </button>
            <p v-else class="end">到底了</p>
          </div>
        </div>

        <div v-else class="empty">
          <p>{{ profile.is_me ? '你还没有发过动态。' : 'TA 还没有发过动态。' }}</p>
          <router-link v-if="profile.is_me" :to="{ name: 'community' }" class="btn btn-primary btn-sm">
            去发一条
          </router-link>
        </div>
      </template>
    </main>

    <Teleport to="body">
      <div v-if="editOpen" class="edit-mask" @click.self="!saving && (editOpen = false)">
          <section class="edit-sheet" role="dialog" aria-label="编辑资料">
            <header class="edit-head">
              <h2>编辑资料</h2>
              <button class="icon-btn" type="button" aria-label="关闭" @click="editOpen = false">
                <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
                  <path d="m5 5 10 10M15 5 5 15" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
                </svg>
              </button>
            </header>

            <div class="avatar-row">
              <UserAvatar :name="form.nickname || myName" :src="form.avatar" :size="64" />
              <div>
                <button class="btn btn-ghost btn-sm" type="button" :disabled="avatarUploading" @click="avatarInput?.click()">
                  {{ avatarUploading ? '上传中…' : '更换头像' }}
                </button>
                <input ref="avatarInput" class="file-input" type="file" accept="image/jpeg,image/png,image/webp" @change="onAvatarChange" />
              </div>
            </div>

            <label class="field">
              <span>昵称</span>
              <input v-model="form.nickname" class="input" maxlength="20" placeholder="1-20 个字符" />
            </label>

            <label class="field">
              <span>简介</span>
              <textarea v-model="form.bio" class="textarea" maxlength="100" rows="3" placeholder="目标、训练习惯、想认识什么样的人…" />
            </label>

            <footer class="edit-foot">
              <button class="btn btn-ghost btn-sm" type="button" :disabled="saving" @click="editOpen = false">取消</button>
              <button class="btn btn-primary btn-sm" type="button" :disabled="saving || avatarUploading" @click="saveProfile">
                <span v-if="saving" class="spinner" />
                {{ saving ? '保存中' : '保存' }}
              </button>
            </footer>
          </section>
      </div>
    </Teleport>

    <ConfirmDialog
      :open="confirmOpen"
      :loading="deleting"
      title="删除这条动态？"
      message="删除后，动态下的点赞和评论也会一并清除，且无法恢复。"
      @confirm="confirmDelete"
      @cancel="confirmOpen = false"
    />
  </div>
</template>

<style scoped>
.user-page {
  min-height: 100vh;
  padding-bottom: 32px;
}

.user-top {
  padding: 14px 0;
}

.user-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-head h1 {
  flex: 1;
  margin: 0;
  font-size: 17px;
  font-weight: 800;
}

.spacer {
  width: 34px;
}

.user-main {
  width: min(640px, calc(100% - 32px));
}

.profile-skeleton {
  height: 280px;
  border: 1px solid var(--line);
  border-radius: 24px;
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

.hero-card {
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.hero-top {
  display: flex;
  align-items: center;
  gap: 14px;
}

.hero-id {
  flex: 1;
  min-width: 0;
}

.hero-id h2 {
  margin: 0;
  overflow: hidden;
  font-size: 22px;
  font-weight: 800;
  letter-spacing: -0.025em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.handle {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 12px;
}

.me-tag {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--lime-soft);
  color: var(--brand-deep);
  font-size: 10px;
  font-weight: 800;
  vertical-align: 1px;
}

.edit-btn {
  flex-shrink: 0;
}

.follow-actions {
  display: flex;
  flex-shrink: 0;
  gap: 8px;
}

.social-line {
  margin: 10px 0 0;
  color: var(--ink-3);
  font-size: 12.5px;
  font-weight: 700;
}

.bio {
  margin: 14px 0 0;
  color: var(--ink-2);
  font-size: 13.5px;
  line-height: 1.75;
  white-space: pre-wrap;
}

.bio.muted {
  color: var(--muted);
}

.joined {
  margin: 4px 0 0;
  color: #a3b0a7;
  font-size: 11px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
}

.stat {
  text-align: center;
}

.stats.two {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.stat strong {
  display: block;
  font-size: 17px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}

.stat span {
  display: block;
  margin-top: 1px;
  color: var(--muted);
  font-size: 10px;
}

.posts-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin: 20px 0 10px;
}

.posts-head h2 {
  margin: 0;
  font-size: 15px;
  font-weight: 800;
}

.posts-head span {
  color: var(--muted);
  font-size: 11.5px;
}

.feed {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.more {
  display: grid;
  place-items: center;
  padding: 8px 0;
}

.end {
  margin: 0;
  color: var(--muted);
  font-size: 11.5px;
}

.empty {
  padding: 40px 16px;
  border: 1px dashed var(--line-strong);
  border-radius: 20px;
  text-align: center;
}

.empty p {
  margin: 0 0 14px;
  color: var(--muted);
  font-size: 13px;
}

.edit-mask {
  position: fixed;
  inset: 0;
  z-index: 70;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(12, 30, 22, 0.42);
  backdrop-filter: blur(4px);
  animation: edit-overlay-in 0.16s ease-out;
}

.edit-sheet {
  width: min(440px, 100%);
  max-height: 88vh;
  overflow-y: auto;
  padding: 20px;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: var(--shadow-lg);
  animation: edit-sheet-in 0.18s ease-out;
}

.edit-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}

.edit-head h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 800;
}

.avatar-row {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 16px;
}

.file-input {
  display: none;
}

.edit-sheet .field + .field {
  margin-top: 12px;
}

.edit-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 18px;
}

@keyframes edit-overlay-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes edit-sheet-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@container (max-width: 640px) {
  .hero-card {
    padding: 16px;
  }

  .hero-id h2 {
    font-size: 19px;
  }

  .stats {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 4px;
  }
}
</style>