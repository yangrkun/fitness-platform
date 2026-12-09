<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

const STORAGE_KEY = 'fitness_terms_agreed'
const visible = ref(localStorage.getItem(STORAGE_KEY) !== '1')

const agreed = computed(() => localStorage.getItem(STORAGE_KEY) === '1')

function accept() {
  localStorage.setItem(STORAGE_KEY, '1')
  visible.value = false
}

function openDoc(doc) {
  // 打开协议页时保留弹窗状态，返回后仍需明确点一次同意。
  router.push({ name: 'legal', params: { doc } })
}
</script>

<template>
  <div v-if="visible && !agreed" class="gate" role="dialog" aria-modal="true" aria-label="隐私与协议确认">
    <div class="gate-card">
      <p class="eyebrow">WELCOME</p>
      <h2>开始前，先确认两件事</h2>
      <p class="gate-text">
        这个产品会保存你的训练记录、对话内容和打卡数据，用于生成个性化计划。
        训练建议由 AI 生成，不能替代医疗意见，身体不适请及时就医。
      </p>
      <p class="gate-links">
        阅读
        <button type="button" class="link" @click="openDoc('terms')">用户协议</button>
        和
        <button type="button" class="link" @click="openDoc('privacy')">隐私政策</button>
      </p>
      <button class="btn btn-primary btn-block" type="button" @click="accept">同意并继续</button>
    </div>
  </div>
</template>

<style scoped>
.gate {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(12, 24, 18, 0.5);
  backdrop-filter: blur(3px);
}

.gate-card {
  width: min(420px, 100%);
  padding: 24px;
  border-radius: 22px;
  background: #ffffff;
  box-shadow: 0 28px 70px rgba(9, 24, 16, 0.3);
}

.gate-card h2 {
  margin: 0 0 10px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.gate-text {
  margin: 0 0 10px;
  color: var(--ink-3);
  font-size: 13.5px;
  line-height: 1.8;
}

.gate-links {
  margin: 0 0 18px;
  color: var(--muted);
  font-size: 12.5px;
}

.link {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>