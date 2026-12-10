<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import LegalGate from './components/LegalGate.vue'
import TabBar from './components/TabBar.vue'
import ToastHost from './components/ToastHost.vue'
import { useAuthStore } from './stores/auth'

const route = useRoute()
const auth = useAuthStore()

const showTab = computed(() => Boolean(route.meta.tab) && auth.isLoggedIn)
</script>

<template>
  <div :class="['app-shell', { 'with-tab': showTab, 'admin-shell': route.meta.admin }]">
    <router-view v-slot="{ Component }">
      <transition name="page" mode="out-in">
        <component :is="Component" />
      </transition>
    </router-view>
  </div>

  <TabBar v-if="showTab" />
  <LegalGate v-if="auth.isLoggedIn" />
  <ToastHost />
</template>

<style>
:root {
  --frame-w: 430px;
}

.app-shell {
  max-width: var(--frame-w);
  margin: 0 auto;
  /* 容器查询：页面内的响应式断点改用 @container (max-width:...)，
     这样在桌面宽屏下、画框只有 430px 时，页面仍然走“手机版”布局，
     而不是按浏览器窗口宽度（1280）去套桌面版布局。 */
  container-type: inline-size;
  container-name: frame;
}

.app-shell.with-tab {
  padding-bottom: 68px;
}

/* 桌面端：整站收进一台“手机”里，宽度固定 430px、居中、带一圈边框和投影。
   手机端（<480px）不加任何限制，照旧铺满屏幕。 */
/* 后台是桌面布局，不能套 430px 手机画框 */
.app-shell.admin-shell {
  max-width: none;
  box-shadow: none;
  background: #ffffff;
}

@media (min-width: 480px) {
  .app-shell {
    min-height: 100vh;
    background: var(--bg);
    box-shadow:
      0 0 0 1px rgba(19, 32, 25, 0.06),
      0 24px 60px rgba(19, 32, 25, 0.12);
  }

  /* 固定定位的底部 Tab、吸底操作栏、全屏弹层，全部收进画框宽度内，
     否则在桌面端会横跨整个浏览器窗口。
     这些类名定义在各组件自己的 scoped 样式里，scoped 会附带 [data-v-xxx]
     把优先级抬高，所以这里必须用 !important 才能覆盖。 */
  .tabbar,
  .chat-compose,
  .comment-bar,
  .detail-actions,
  .profile-panel,
  .overlay,
  .gate,
  .composer-mask,
  .drawer-mask,
  .edit-mask,
  .exercise-mask,
  .modal-backdrop {
    left: calc(50% - var(--frame-w) / 2) !important;
    right: auto !important;
    width: var(--frame-w) !important;
    max-width: var(--frame-w) !important;
  }
}
</style>