<script setup>
defineProps({
  title: { type: String, required: true },
  eyebrow: { type: String, default: '' },
  back: { type: Boolean, default: false }
})

defineEmits(['back'])
</script>

<template>
  <header class="page-header">
    <div class="page-header-inner">
      <button
        v-if="back"
        class="icon-btn page-header-back"
        type="button"
        aria-label="返回"
        @click="$emit('back')"
      >
        <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
          <path d="M12 4 6 10l6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
      </button>

      <div class="page-header-text">
        <p v-if="eyebrow" class="eyebrow">{{ eyebrow }}</p>
        <h1>{{ title }}</h1>
      </div>

      <div class="page-header-actions">
        <slot name="actions" />
      </div>
    </div>
  </header>
</template>

<style scoped>
.page-header {
  padding: 16px 0 12px;
}

.page-header-inner {
  display: flex;
  align-items: center;
  gap: 12px;
  width: min(1180px, calc(100% - 48px));
  margin: 0 auto;
}

.page-header-back {
  width: 36px;
  height: 36px;
  flex-shrink: 0;
}

.page-header-text {
  flex: 1;
  min-width: 0;
}

.page-header-text .eyebrow {
  margin: 0 0 4px;
}

.page-header-text h1 {
  margin: 0;
  overflow: hidden;
  color: var(--color-text);
  font-size: 22px;
  font-weight: 800;
  letter-spacing: -0.03em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.page-header-actions {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 8px;
}

@container (max-width: 640px) {
  .page-header-inner {
    width: calc(100% - 32px);
  }

  .page-header-text h1 {
    font-size: 20px;
  }
}
</style>
