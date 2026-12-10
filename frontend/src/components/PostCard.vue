<script setup>
import { computed } from 'vue'

import UserAvatar from './UserAvatar.vue'

const props = defineProps({
  post: { type: Object, required: true },
  // 详情页复用了同一张卡片，那里不需要再出现「查看详情」
  detailLink: { type: Boolean, default: true }
})

defineEmits(['like', 'open', 'delete'])

function parseTime(value) {
  if (!value) return null
  const date = new Date(String(value).replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? null : date
}

const timeLabel = computed(() => {
  const date = parseTime(props.post.create_time)
  if (!date) return ''
  const diff = (Date.now() - date.getTime()) / 1000
  if (diff < 60) return '刚刚'
  if (diff < 3600) return `${Math.floor(diff / 60)} 分钟前`
  if (diff < 86400) return `${Math.floor(diff / 3600)} 小时前`
  const hhmm = `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
  if (diff < 86400 * 2) return `昨天 ${hhmm}`
  if (diff < 86400 * 7) return `${Math.floor(diff / 86400)} 天前`
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日`
})

const thumbClass = computed(() => {
  const count = props.post.images.length
  if (count === 1) return 'count-1'
  if (count === 2) return 'count-2'
  return 'count-many'
})
</script>

<template>
  <article class="post-card">
    <header class="post-head">
      <router-link :to="{ name: 'user', params: { userId: post.author.id } }">
        <UserAvatar :name="post.author.nickname" :src="post.author.avatar" :size="42" />
      </router-link>
      <div class="who">
        <router-link :to="{ name: 'user', params: { userId: post.author.id } }" class="nick">
          {{ post.author.nickname }}
        </router-link>
        <p class="meta">@{{ post.author.username }} · {{ timeLabel }}</p>
      </div>
      <button
        v-if="post.is_mine"
        class="icon-btn danger"
        type="button"
        title="删除动态"
        aria-label="删除动态"
        @click="$emit('delete', post)"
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
    </header>

    <p v-if="post.content" class="content" @click="$emit('open', post)">{{ post.content }}</p>

    <div
      v-if="post.images.length"
      :class="['thumbs', thumbClass]"
      role="button"
      tabindex="0"
      @click="$emit('open', post)"
      @keydown.enter="$emit('open', post)"
    >
      <img v-for="(image, index) in post.images" :key="`${image}-${index}`" :src="image" alt="" loading="lazy" />
    </div>

    <footer class="post-actions">
      <button
        type="button"
        :class="['act', { on: post.liked }]"
        :aria-pressed="post.liked"
        @click="$emit('like', post)"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" :fill="post.liked ? 'currentColor' : 'none'">
          <path
            d="M12 20s-7.2-4.5-8.8-9A5 5 0 0 1 12 6.3 5 5 0 0 1 20.8 11C19.2 15.5 12 20 12 20Z"
            stroke="currentColor"
            stroke-width="1.7"
            stroke-linejoin="round"
          />
        </svg>
        <span>{{ post.like_count }}</span>
      </button>
      <button type="button" class="act" @click="$emit('open', post)">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
          <path
            d="M20 12.4c0 3.6-3.6 6.5-8 6.5-1 0-2-.15-2.9-.42L5 20l1.1-3.1A6.3 6.3 0 0 1 4 12.4c0-3.6 3.6-6.5 8-6.5s8 2.9 8 6.5Z"
            stroke="currentColor"
            stroke-width="1.7"
            stroke-linejoin="round"
          />
        </svg>
        <span>{{ post.comment_count }}</span>
      </button>
      <span v-if="detailLink" class="open-hint">查看详情</span>
    </footer>
  </article>
</template>

<style scoped>
.post-card {
  padding: 18px 18px 12px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.post-head {
  display: flex;
  align-items: center;
  gap: 11px;
}

.who {
  flex: 1;
  min-width: 0;
}

.nick {
  display: inline-block;
  max-width: 100%;
  overflow: hidden;
  color: var(--ink);
  font-size: 14.5px;
  font-weight: 800;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nick:hover {
  color: var(--brand);
}

.meta {
  margin: 2px 0 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 11.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.content {
  margin: 13px 0 0;
  color: var(--ink-2);
  font-size: 14.5px;
  line-height: 1.75;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  cursor: pointer;
}

.thumbs {
  display: grid;
  gap: 6px;
  margin-top: 12px;
  overflow: hidden;
  border-radius: 16px;
  cursor: pointer;
}

.thumbs img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  background: var(--surface-soft);
}

.thumbs.count-1 {
  grid-template-columns: 1fr;
}

.thumbs.count-1 img {
  max-height: 340px;
  aspect-ratio: 4 / 3;
}

.thumbs.count-2 {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.thumbs.count-2 img,
.thumbs.count-many img {
  aspect-ratio: 1 / 1;
}

.thumbs.count-many {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.post-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
}

.act {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 10px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 12.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  transition:
    background-color 0.18s ease,
    color 0.18s ease;
}

.act:hover {
  background: var(--surface-soft);
  color: var(--ink-2);
}

.act.on {
  color: var(--danger);
}

.open-hint {
  margin-left: auto;
  color: #a3b0a7;
  font-size: 11px;
  font-weight: 600;
}

@container (max-width: 640px) {
  .post-card {
    padding: 15px 15px 10px;
    border-radius: 18px;
  }
}
</style>