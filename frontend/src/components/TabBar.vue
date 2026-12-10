<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()

const tabs = [
  { key: 'community', label: '社区', to: { name: 'community' } },
  { key: 'messages', label: '消息', to: { name: 'messages' } },
  { key: 'home', label: '首页', to: { name: 'home' }, center: true },
  { key: 'shop', label: '商城', to: { name: 'coach', query: { tab: 'market' } } },
  { key: 'profile', label: '我的', to: { name: 'profile' } }
]

const activeKey = computed(() => {
  if (route.name === 'community') return 'community'
  if (route.name === 'messages') return 'messages'
  // 项目列表和教练页都属于「商城」这一格
  if (route.name === 'coach' || route.name === 'projects') return 'shop'
  if (route.name === 'profile') return 'profile'
  return 'home'
})
</script>

<template>
  <nav class="tabbar" aria-label="主导航">
    <div class="tabbar-inner">
      <router-link
        v-for="tab in tabs"
        :key="tab.key"
        :to="tab.to"
        :class="['tab-item', { active: activeKey === tab.key, center: tab.center }]"
      >
        <span :class="['tab-icon', { 'icon-wrap': tab.center }]">
          <svg v-if="tab.key === 'community'" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="9" cy="8.4" r="3.1" stroke="currentColor" stroke-width="1.7" />
            <path d="M3.6 19.4c0-2.9 2.4-5.2 5.4-5.2s5.4 2.3 5.4 5.2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
            <path d="M15.6 5.6a3 3 0 0 1 0 5.7M17.2 14.6c2 .5 3.4 2.3 3.4 4.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
          <svg v-else-if="tab.key === 'messages'" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v8A2.5 2.5 0 0 1 17.5 17H10l-4.2 3v-3H6.5A2.5 2.5 0 0 1 4 14.5v-8Z"
              stroke="currentColor"
              stroke-width="1.7"
              stroke-linejoin="round"
            />
            <path d="M8.4 9.2h7.2M8.4 12.4h4.6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
          <svg v-else-if="tab.key === 'home'" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M4 10.6 12 4l8 6.6V19a1.4 1.4 0 0 1-1.4 1.4h-4v-5.6H9.4v5.6h-4A1.4 1.4 0 0 1 4 19v-8.4Z"
              stroke="currentColor"
              stroke-width="1.7"
              stroke-linejoin="round"
            />
          </svg>
          <svg v-else-if="tab.key === 'shop'" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M5 8h14l-1.1 11.2a1.4 1.4 0 0 1-1.4 1.3H7.5a1.4 1.4 0 0 1-1.4-1.3L5 8Z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" />
            <path d="M9 8V6a3 3 0 0 1 6 0v2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="12" cy="8.2" r="3.4" stroke="currentColor" stroke-width="1.7" />
            <path d="M5 20c0-3.5 3.1-6 7-6s7 2.5 7 6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
        </span>
        <span class="tab-label">{{ tab.label }}</span>
      </router-link>
    </div>
  </nav>
</template>

<style scoped>
.tabbar {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 40;
  padding-bottom: env(safe-area-inset-bottom, 0px);
  border-top: 1px solid rgba(224, 231, 220, 0.9);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(14px);
}

.tabbar-inner {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  width: min(640px, 100%);
  margin: 0 auto;
}

.tab-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  padding: 8px 0 7px;
  border: none;
  background: transparent;
  color: #8c9a91;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  transition: color 0.18s ease;
}

.tab-icon {
  display: grid;
  place-items: center;
}

.tab-icon svg {
  width: 22px;
  height: 22px;
}

.tab-item.center {
  margin-top: -10px;
}

.tab-icon.icon-wrap {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: transparent;
  transition: background 0.18s ease;
}

.tab-item.active .tab-icon.icon-wrap {
  background: var(--lime-soft);
}

.tab-icon.icon-wrap svg {
  width: 26px;
  height: 26px;
}

.tab-item.center .tab-label {
  font-size: 11px;
  font-weight: 800;
}

.tab-item.active {
  color: var(--brand);
}

.tab-item:active {
  opacity: 0.7;
}
</style>
