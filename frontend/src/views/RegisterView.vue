<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import AuthLayout from '../components/AuthLayout.vue'
import CaptchaField from '../components/CaptchaField.vue'
import { register } from '../api'
import { useToast } from '../composables/useToast'

const router = useRouter()
const toast = useToast()

const form = reactive({
  username: '',
  password: '',
  confirm: '',
  captcha: ''
})
const loading = ref(false)
const captchaRef = ref(null)

async function submit() {
  const username = form.username.trim()

  if (username.length < 2) {
    toast.error('用户名至少 2 个字符')
    return
  }
  if (form.password.length < 6) {
    toast.error('密码至少 6 位')
    return
  }
  if (form.password !== form.confirm) {
    toast.error('两次输入的密码不一致')
    return
  }
  if (form.captcha.length < 4) {
    toast.error('请输入图中的 4 位验证码')
    return
  }

  loading.value = true
  try {
    await register({
      username,
      password: form.password,
      captcha_id: captchaRef.value?.getCaptchaId() ?? null,
      captcha_code: form.captcha
    })
    toast.success('注册成功，请登录')
    router.replace({ name: 'login', query: { username } })
  } catch (error) {
    toast.error(error.message)
    // 验证码一次性使用，失败后必须换一张
    form.captcha = ''
    captchaRef.value?.refresh()
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout>
    <div class="auth-form">
      <p class="eyebrow">CREATE ACCOUNT</p>
      <h1>创建账号</h1>
      <p class="sub">注册后即可创建你的第一个健身项目。</p>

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
            placeholder="2-50 个字符，不含空格"
          />
        </label>

        <label class="field">
          <span>密码</span>
          <input
            v-model="form.password"
            class="input"
            type="password"
            name="password"
            autocomplete="new-password"
            maxlength="128"
            placeholder="至少 6 位"
          />
        </label>

        <label class="field">
          <span>确认密码</span>
          <input
            v-model="form.confirm"
            class="input"
            type="password"
            name="confirm-password"
            autocomplete="new-password"
            maxlength="128"
            placeholder="请再次输入密码"
          />
        </label>

        <CaptchaField ref="captchaRef" v-model="form.captcha" />

        <button class="btn btn-primary btn-block" type="submit" :disabled="loading">
          <span v-if="loading" class="spinner" />
          {{ loading ? '注册中…' : '注册' }}
        </button>
      </form>

      <p class="switch">
        已有账号？
        <router-link to="/login">返回登录</router-link>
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