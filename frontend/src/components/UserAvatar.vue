<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, default: '' },
  src: { type: String, default: '' },
  size: { type: Number, default: 36 },
  square: { type: Boolean, default: false }
})

const initial = computed(() => (props.name || '训').slice(0, 1).toUpperCase())
const style = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  fontSize: `${Math.max(12, Math.round(props.size * 0.4))}px`,
  borderRadius: props.square ? `${Math.round(props.size * 0.3)}px` : '50%'
}))
</script>

<template>
  <span class="user-avatar" :style="style">
    <img v-if="src" :src="src" alt="" loading="lazy" />
    <template v-else>{{ initial }}</template>
  </span>
</template>

<style scoped>
.user-avatar {
  display: inline-grid;
  place-items: center;
  flex-shrink: 0;
  overflow: hidden;
  background: var(--lime-soft);
  color: var(--brand-deep);
  font-weight: 800;
  line-height: 1;
}

.user-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
</style>