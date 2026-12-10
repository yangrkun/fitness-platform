<script setup>
defineProps({
  exercise: { type: Object, default: null }
})

defineEmits(['close'])
</script>

<template>
  <div
    v-if="exercise"
    class="exercise-mask"
    role="dialog"
    aria-modal="true"
    @click.self="$emit('close')"
  >
    <div class="exercise-sheet">
      <header class="exercise-head">
        <div>
          <h2>{{ exercise.name }}</h2>
          <p class="exercise-sub">
            {{ exercise.target }}<template v-if="exercise.equipment"> · {{ exercise.equipment }}</template>
          </p>
        </div>
        <button class="exercise-close" type="button" aria-label="关闭说明" @click="$emit('close')">✕</button>
      </header>

      <div class="exercise-body">
        <h3>怎么做</h3>
        <ol>
          <li v-for="(step, index) in exercise.steps" :key="index">{{ step }}</li>
        </ol>

        <template v-if="exercise.tips && exercise.tips.length">
          <h3>要点</h3>
          <ul>
            <li v-for="(tip, index) in exercise.tips" :key="index">{{ tip }}</li>
          </ul>
        </template>

        <template v-if="exercise.mistakes && exercise.mistakes.length">
          <h3>常见错误</h3>
          <ul class="exercise-mistakes">
            <li v-for="(bad, index) in exercise.mistakes" :key="index">{{ bad }}</li>
          </ul>
        </template>

        <p class="exercise-footnote">动作要点仅供参考，如有伤病或疼痛请先咨询专业人士。</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.exercise-mask {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(12, 24, 18, 0.46);
  backdrop-filter: blur(2px);
}

.exercise-sheet {
  width: min(520px, 100%);
  max-height: min(78vh, 640px);
  display: flex;
  flex-direction: column;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 24px 60px rgba(9, 24, 16, 0.28);
  overflow: hidden;
}

.exercise-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 22px 14px;
  border-bottom: 1px solid #eef1ec;
}

.exercise-head h2 {
  margin: 0;
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.exercise-sub {
  margin: 5px 0 0;
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
}

.exercise-close {
  flex-shrink: 0;
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 50%;
  background: #f2f5f1;
  color: var(--ink-3);
  font-size: 13px;
  cursor: pointer;
}

.exercise-body {
  padding: 16px 22px 20px;
  overflow-y: auto;
}

.exercise-body h3 {
  margin: 16px 0 8px;
  font-size: 13px;
  font-weight: 800;
  color: var(--brand-deep);
}

.exercise-body h3:first-child {
  margin-top: 2px;
}

.exercise-body ol,
.exercise-body ul {
  margin: 0;
  padding-left: 20px;
  display: grid;
  gap: 7px;
}

.exercise-body li {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ink-2);
}

.exercise-mistakes li {
  color: #9a3d2f;
}

.exercise-footnote {
  margin: 18px 0 0;
  padding-top: 12px;
  border-top: 1px dashed #e4e9e2;
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.6;
}

@container (max-width: 640px) {
  .exercise-mask {
    align-items: flex-end;
    padding: 0;
  }

  .exercise-sheet {
    width: 100%;
    max-height: 84vh;
    border-radius: 18px 18px 0 0;
  }
}
</style>
