<script setup>
const planRows = [
  { day: 'MON', name: '胸 · 肩 · 三头', width: '78%' },
  { day: 'WED', name: '背 · 二头', width: '66%' },
  { day: 'FRI', name: '腿 · 核心', width: '88%' },
  { day: 'SUN', name: '低强度有氧', width: '48%' }
]
</script>

<template>
  <div class="auth-shell">
    <section class="auth-visual">
      <router-link class="brand on-dark" to="/">
        <span class="brand-mark">F</span>
        <span>燃动 FitCoach</span>
      </router-link>

      <div class="visual-content">
        <p class="visual-eyebrow">AI PERSONAL TRAINER</p>
        <h1 class="auth-headline">让每一次训练，<br /><em>都有据可依。</em></h1>
        <p class="auth-lead">
          结合你的身体档案、伤病情况与饮食偏好，AI 私教基于公共健身知识库，生成可执行的训练与饮食方案。
        </p>
        <ul class="feature-list">
          <li><span class="check">✓</span> RAG 知识库支撑，动作描述更标准</li>
          <li><span class="check">✓</span> 项目级上下文隔离，记忆互不干扰</li>
          <li><span class="check">✓</span> 每次方案附带安全提示与免责声明</li>
        </ul>
      </div>

      <div class="plan-card">
        <div class="plan-card-head">
          <span>本周训练预览</span>
          <span class="plan-badge">4 DAYS</span>
        </div>
        <div v-for="row in planRows" :key="row.day" class="plan-row">
          <span class="plan-day">{{ row.day }}</span>
          <span class="plan-name">{{ row.name }}</span>
          <span class="bar"><i :style="{ width: row.width }" /></span>
        </div>
        <p class="plan-note">AI 生成内容仅作参考，不能替代医生或专业营养师。</p>
      </div>
    </section>

    <section class="auth-form-side">
      <div class="auth-card">
        <router-link class="brand mobile-brand" to="/">
          <span class="brand-mark">F</span>
          <span>燃动 FitCoach</span>
        </router-link>

        <slot />

        <p class="auth-footnote">
          本平台生成内容仅供参考，不能替代医生、专业营养师；身体出现刺痛请立即停止训练。
        </p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.auth-shell {
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  min-height: 100vh;
}

.auth-visual {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 48px;
  overflow: hidden;
  padding: clamp(32px, 5vw, 64px);
  color: #f5f8f2;
  background:
    radial-gradient(700px 420px at 86% 12%, rgba(216, 243, 111, 0.18), transparent 60%),
    linear-gradient(150deg, #0a2b1f 0%, #10462f 55%, #17694a 100%);
}

.auth-visual::before {
  content: "";
  position: absolute;
  top: -150px;
  right: -180px;
  width: 520px;
  height: 520px;
  border: 1px solid rgba(216, 243, 111, 0.22);
  border-radius: 50%;
}

.auth-visual::after {
  content: "";
  position: absolute;
  right: -60px;
  bottom: -140px;
  width: 380px;
  height: 380px;
  border: 1px solid rgba(216, 243, 111, 0.14);
  border-radius: 50%;
}

.visual-content {
  position: relative;
  z-index: 1;
  max-width: 540px;
}

.visual-eyebrow {
  margin: 0 0 18px;
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.24em;
  color: rgba(216, 243, 111, 0.8);
}

.auth-headline {
  margin: 0 0 20px;
  font-size: clamp(34px, 4.3vw, 58px);
  font-weight: 800;
  line-height: 1.08;
  letter-spacing: -0.035em;
}

.auth-headline em {
  font-style: normal;
  color: var(--lime);
}

.auth-lead {
  max-width: 450px;
  margin: 0;
  color: rgba(245, 248, 242, 0.72);
  font-size: 15px;
  line-height: 1.85;
}

.feature-list {
  display: grid;
  gap: 14px;
  margin-top: 36px;
  padding: 0;
  list-style: none;
}

.feature-list li {
  display: flex;
  align-items: center;
  gap: 11px;
  color: rgba(245, 248, 242, 0.86);
  font-size: 14px;
}

.check {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  border-radius: 50%;
  background: rgba(216, 243, 111, 0.15);
  color: var(--lime);
  font-size: 11px;
  font-weight: 800;
}

.plan-card {
  position: relative;
  z-index: 1;
  width: min(420px, 100%);
  padding: 22px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.07);
  backdrop-filter: blur(14px);
}

.plan-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 700;
}

.plan-badge {
  padding: 4px 9px;
  border-radius: 999px;
  background: rgba(216, 243, 111, 0.14);
  color: var(--lime);
  font-size: 9.5px;
  letter-spacing: 0.12em;
}

.plan-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.plan-day {
  width: 34px;
  color: rgba(245, 248, 242, 0.48);
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.plan-name {
  flex: 1;
  color: rgba(245, 248, 242, 0.86);
  font-size: 12px;
}

.bar {
  width: 84px;
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.12);
}

.bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--lime);
}

.plan-note {
  margin: 12px 0 0;
  color: rgba(245, 248, 242, 0.42);
  font-size: 10.5px;
  line-height: 1.6;
}

.auth-form-side {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 24px;
}

.auth-card {
  width: min(420px, 100%);
}

.mobile-brand {
  display: none;
  margin-bottom: 40px;
}

.auth-footnote {
  margin: 30px 0 0;
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.7;
  text-align: center;
}

@container (max-width: 980px) {
  .auth-shell {
    grid-template-columns: 1fr;
  }

  .auth-visual {
    display: none;
  }

  .auth-form-side {
    align-items: flex-start;
    min-height: 100vh;
    padding: clamp(40px, 9vh, 88px) 24px 48px;
  }

  .mobile-brand {
    display: inline-flex;
  }
}
</style>
