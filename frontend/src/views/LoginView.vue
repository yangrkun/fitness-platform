<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AuthLayout from '../components/AuthLayout.vue'
import { login } from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const form = reactive({
  username: typeof route.query.username === 'string' ? route.query.username : '',
  password: ''
})
const loading = ref(false)

async function submit() {
  const username = form.username.trim()
  if (!username || !form.password) {
    toast.error('请输入用户名和密码')
    return
  }

  loading.value = true
  try {
    const data = await login({ username, password: form.password })
    auth.setAuth(data.token, username)
    toast.success('登录成功')
    const redirect =
      typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/')
        ? route.query.redirect
        : '/'
    router.replace(redirect)
  } catch (error) {
    toast.error(error.message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout>
    <div class="auth-form">
      <p class="eyebrow">WELCOME BACK</p>
      <h1>欢迎回来</h1>
      <p class="sub">登录后继续你的训练计划。</p>

      <form class="form-stack" @submit.prevent="submit">
        <label class="field">
          <span>用户名</span>
          <input
            v-model.trim="form.username"
            class="input"
            type="text"
            name="username"
            autocomplete="username"
            maxlength="50"
            placeholder="请输入用户名"
          />
        </label>

        <label class="field">
          <span>密码</span>
          <input
            v-model="form.password"
            class="input"
            type="password"
            name="password"
            autocomplete="current-password"
            maxlength="128"
            placeholder="请输入密码"
          />
        </label>

        <button class="btn btn-primary btn-block" type="submit" :disabled="loading">
          <span v-if="loading" class="spinner" />
          {{ loading ? '登录中…' : '登录' }}
        </button>
      </form>

      <p class="switch">
        还没有账号？
        <router-link to="/register">立即注册</router-link>
      </p>
    </div>
  </AuthLayout>
</template>

<style scoped>
.auth-form h1 {
  margin: 0 0 8px;
  font-size: 34px;
  line-height: 1.15;
  letter-spacing: -0.03em;
}

.auth-form .sub {
  margin: 0 0 32px;
  color: var(--muted);
  font-size: 14px;
}

.form-stack {
  display: grid;
  gap: 18px;
}

.switch {
  margin: 24px 0 0;
  color: var(--muted);
  font-size: 14px;
  text-align: center;
}

.switch a {
  color: var(--brand);
  font-weight: 700;
}

.switch a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
