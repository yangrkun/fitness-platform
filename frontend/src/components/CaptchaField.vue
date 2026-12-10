<script setup>
import { onMounted, ref } from 'vue'

import { fetchCaptcha } from '../api'

const props = defineProps({
  modelValue: { type: String, default: '' },
  hint: { type: String, default: '看不清？点击图片换一张' }
})
const emit = defineEmits(['update:modelValue'])

const captchaId = ref('')
const image = ref('')
const loading = ref(false)

async function refresh() {
  loading.value = true
  try {
    const data = await fetchCaptcha()
    captchaId.value = data.captcha_id
    image.value = data.image
  } catch (error) {
    // 拿不到验证码时把 id 置空，后端会按「未通过」处理，不会误放行
    captchaId.value = ''
    image.value = ''
  } finally {
    loading.value = false
  }
}

function onInput(event) {
  emit('update:modelValue', event.target.value.toUpperCase())
}

onMounted(refresh)

defineExpose({
  refresh,
  // 用函数取 id，避免把 ref 直接暴露出去后被当成对象
  getCaptchaId: () => captchaId.value
})
</script>

<template>
  <label class="field captcha-field">
    <span>验证码</span>
    <div class="captcha-row">
      <input
        :value="props.modelValue"
        class="input captcha-input"
        type="text"
        name="captcha"
        inputmode="text"
        autocomplete="off"
        maxlength="4"
        placeholder="图中 4 位字符"
        @input="onInput"
      />
      <button
        type="button"
        class="captcha-image"
        :class="{ 'is-loading': loading }"
        title="点击刷新"
        :disabled="loading"
        @click="refresh"
      >
        <img v-if="image" :src="image" alt="验证码，点击刷新" />
        <span v-else class="captcha-placeholder">{{ loading ? '加载中' : '点击加载' }}</span>
      </button>
    </div>
    <small class="captcha-hint">{{ props.hint }}</small>
  </label>
</template>

<style scoped>
.captcha-row {
  display: flex;
  gap: 10px;
  align-items: stretch;
}

.captcha-input {
  flex: 1;
  min-width: 0;
  letter-spacing: 0.28em;
  text-transform: uppercase;
}

.captcha-image {
  flex: 0 0 auto;
  width: 120px;
  height: 46px;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #f7f8f6;
  cursor: pointer;
  transition: border-color 0.15s ease;
}

.captcha-image:hover {
  border-color: var(--brand);
}

.captcha-image img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.captcha-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  font-size: 12px;
  color: var(--muted);
}

.captcha-hint {
  color: var(--muted);
  font-size: 12px;
}

@container (max-width: 640px) {
  .captcha-image {
    width: 104px;
  }
}
</style>