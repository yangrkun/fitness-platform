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
  <div :class="['app-shell', { 'with-tab': showTab }]">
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
.app-shell.with-tab {
  padding-bottom: 68px;
}
</style>