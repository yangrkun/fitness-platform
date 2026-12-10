<script setup>
import { computed, onUnmounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AuthLayout from '../components/AuthLayout.vue'
import CaptchaField from '../components/CaptchaField.vue'
import { login, loginByCode, sendSmsCode } from '../api'
import { useToast } from '../composables/useToast'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const form = reactive({
  username: typeof route.query.username === 'string' ? route.query.username : '',
  password: '',
  captcha: ''
})
const loading = ref(false)
// 懒触发：正常登录不显示验证码，连续失败后后端返回 428 才出现
const needCaptcha = ref(false)
const captchaRef = ref(null)

const mode = ref('password')
const codeForm = reactive({ phone: '', code: '' })
const demoCode = ref('')
const sendingCode = ref(false)
const codeLoading = ref(false)
const cooldown = ref(0)
let cooldownTimer = null

const phoneValid = computed(() => /^1\d{10}$/.test(codeForm.phone.trim()))
const canSendCode = computed(
  () => phoneValid.value && cooldown.value === 0 && !sendingCode.value
)

function goAfterLogin() {
  const redirect =
    typeof route.query.redirect === 'string' && route.query.redirect.startsWith('/')
      ? route.query.redirect
      : '/'
  router.replace(redirect)
}

function clearCooldown() {
  if (cooldownTimer) {
    clearInterval(cooldownTimer)
    cooldownTimer = null
  }
}

function startCooldown(seconds = 60) {
  clearCooldown()
  cooldown.value = seconds
  cooldownTimer = setInterval(() => {
    cooldown.value -= 1
    if (cooldown.value <= 0) {
      clearCooldown()
    }
  }, 1000)
}

async function sendCode() {
  if (!canSendCode.value) return
  sendingCode.value = true
  try {
    const data = await sendSmsCode(codeForm.phone.trim())
    demoCode.value = data.code
    startCooldown(60)
  } catch (error) {
    toast.error(error.message || '发送失败，请稍后重试')
  } finally {
    sendingCode.value = false
  }
}

function fillDemoCode() {
  if (demoCode.value) {
    codeForm.code = demoCode.value
  }
}

async function submitCode() {
  if (!phoneValid.value) {
    toast.error('请输入正确的手机号')
    return
  }
  const code = codeForm.code.trim()
  if (!code) {
    toast.error('请输入验证码')
    return
  }

  codeLoading.value = true
  try {
    const data = await loginByCode({
      phone: codeForm.phone.trim(),
      code
    })
    auth.setAuth(data.token, data.username, data.user_id)
    toast.success('登录成功')
    goAfterLogin()
  } catch (error) {
    toast.error(error.message)
  } finally {
    codeLoading.value = false
  }
}

onUnmounted(clearCooldown)

async function submit() {
  const username = form.username.trim()
  if (!username || !form.password) {
    toast.error('请输入用户名和密码')
    return
  }
  if (needCaptcha.value && form.captcha.length < 4) {
    toast.error('请输入图中的 4 位验证码')
    return
  }

  loading.value = true
  try {
    const data = await login({
      username,
      password: form.password,
      captcha_id: needCaptcha.value ? (captchaRef.value?.getCaptchaId() ?? null) : null,
      captcha_code: needCaptcha.value ? form.captcha : null
    })
    auth.setAuth(data.token, data.username || username, data.user_id)
    toast.success('登录成功')
    goAfterLogin()
  } catch (error) {
    if (error.status === 428) {
      needCaptcha.value = true
      form.captcha = ''
      toast.error(error.message)
      // 组件刚挂载时会自动拉一张，稍后再刷新一次保证是新图
      setTimeout(() => captchaRef.value?.refresh(), 0)
    } else {
      toast.error(error.message)
      if (needCaptcha.value) {
        form.captcha = ''
        captchaRef.value?.refresh()
      }
    }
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

      <div class="mode-switch" role="tablist" aria-label="登录方式">
        <button
          type="button"
          :class="['mode-btn', { active: mode === 'password' }]"
          @click="mode = 'password'"
        >
          密码登录
        </button>
        <button
          type="button"
          :class="['mode-btn', { active: mode === 'code' }]"
          @click="mode = 'code'"
        >
          验证码登录
        </button>
      </div>

      <form v-if="mode === 'password'" class="form-stack" @submit.prevent="submit">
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

        <CaptchaField
          v-if="needCaptcha"
          ref="captchaRef"
          v-model="form.captcha"
          hint="连续登录失败，请完成验证码；看不清可点击图片刷新"
        />

        <button class="btn btn-primary btn-block" type="submit" :disabled="loading">
          <span v-if="loading" class="spinner" />
          {{ loading ? '登录中…' : '登录' }}
        </button>
      </form>

      <form v-else class="form-stack" @submit.prevent="submitCode">
        <label class="field">
          <span>手机号</span>
          <input
            v-model.trim="codeForm.phone"
            class="input"
            type="tel"
            inputmode="tel"
            name="phone"
            autocomplete="tel"
            maxlength="11"
            placeholder="请输入 11 位手机号"
          />
        </label>

        <div class="field">
          <span>验证码</span>
          <div class="code-row">
            <input
              v-model.trim="codeForm.code"
              class="input"
              type="text"
              inputmode="numeric"
              name="code"
              maxlength="6"
              placeholder="6 位验证码"
            />
            <button
              class="btn btn-ghost btn-sm code-btn"
              type="button"
              :disabled="!canSendCode"
              @click="sendCode"
            >
              {{ cooldown > 0 ? `${cooldown}s 后重发` : sendingCode ? '发送中…' : '获取验证码' }}
            </button>
          </div>
        </div>

        <button
          v-if="demoCode"
          class="demo-code"
          type="button"
          @click="fillDemoCode"
        >
          演示验证码：<strong>{{ demoCode }}</strong>（演示环境，未接短信）
        </button>

        <button
          class="btn btn-primary btn-block"
          type="submit"
          :disabled="codeLoading"
        >
          <span v-if="codeLoading" class="spinner" />
          {{ codeLoading ? '登录中…' : '登录' }}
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

.mode-switch {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  margin-bottom: 22px;
  padding: 4px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
}

.mode-btn {
  padding: 9px 12px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
  transition: background-color 0.18s ease, color 0.18s ease;
}

.mode-btn.active {
  background: var(--brand);
  color: #ffffff;
}

.code-row {
  display: flex;
  align-items: stretch;
  gap: 8px;
}

.code-row .input {
  flex: 1;
  min-width: 0;
}

.code-btn {
  flex-shrink: 0;
  white-space: nowrap;
}

.demo-code {
  width: 100%;
  padding: 10px 12px;
  border: 1px dashed var(--line-strong);
  border-radius: 12px;
  background: var(--brand-soft);
  color: var(--ink-3);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.demo-code strong {
  color: var(--brand);
  font-family: "SFMono-Regular", Consolas, "Liberation Mono", monospace;
  font-size: 13px;
  letter-spacing: 0.08em;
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