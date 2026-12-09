import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './App.vue'
import router from './router'
import './styles/main.css'

createApp(App).use(createPinia()).use(router).mount('#app')

// PWA：注册 Service Worker，让浏览器判定为「可安装」，并可加到手机桌面。
if ('serviceWorker' in navigator) {
  const canRegister =
    window.location.protocol === 'https:' || ['localhost', '127.0.0.1'].includes(window.location.hostname)
  if (canRegister) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js').catch(() => {
        // 注册失败不影响正常使用，只是不具备离线与安装能力。
      })
    })
  }
}