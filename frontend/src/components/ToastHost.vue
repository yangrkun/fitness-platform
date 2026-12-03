<script setup>
import { useToast } from '../composables/useToast'

const { state, remove } = useToast()
</script>

<template>
  <Teleport to="body">
    <div class="toast-host" aria-live="polite">
      <TransitionGroup name="toast">
        <button
          v-for="item in state.items"
          :key="item.id"
          type="button"
          :class="['toast', item.type]"
          @click="remove(item.id)"
        >
          <span class="toast-icon">
            <svg v-if="item.type === 'success'" width="14" height="14" viewBox="0 0 16 16" fill="none">
              <path d="m3.5 8.5 3 3 6-7" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <svg v-else width="14" height="14" viewBox="0 0 16 16" fill="none">
              <path d="M8 4.5v4.2M8 11.4v.1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
              <circle cx="8" cy="8" r="6.2" stroke="currentColor" stroke-width="1.4" />
            </svg>
          </span>
          <span class="toast-text">{{ item.message }}</span>
        </button>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.toast-host {
  position: fixed;
  top: 22px;
  left: 50%;
  z-index: 3000;
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: min(420px, calc(100vw - 32px));
  transform: translateX(-50%);
  pointer-events: none;
}

.toast {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 12px 16px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #ffffff;
  color: var(--ink-2);
  font-size: 13.5px;
  font-weight: 600;
  text-align: left;
  box-shadow: 0 16px 40px rgba(19, 32, 25, 0.16);
  pointer-events: auto;
  cursor: pointer;
}

.toast-icon {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  flex-shrink: 0;
  border-radius: 50%;
}

.toast.success .toast-icon {
  background: var(--brand-soft);
  color: var(--brand);
}

.toast.error {
  border-color: #f0cfca;
}

.toast.error .toast-icon {
  background: var(--danger-soft);
  color: var(--danger);
}

.toast-text {
  min-width: 0;
  word-break: break-word;
}

.toast-enter-active,
.toast-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.98);
}
</style>
