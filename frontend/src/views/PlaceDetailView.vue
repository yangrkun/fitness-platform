<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useToast } from '../composables/useToast'
import { formatDistance } from '../utils/geo'
import { hasAmapKey, loadAmap } from '../utils/amap'

const router = useRouter()
const toast = useToast()

/** 列表页通过 history state 传完整 poi；直接访问/状态丢失时为 null。 */
function readPlaceFromHistory() {
  const state = window.history.state
  return state?.state?.place || state?.place || null
}

const place = ref(readPlaceFromHistory())
const mapEl = ref(null)
const mapStatus = ref(
  place.value ? (hasAmapKey ? 'loading' : 'missing') : 'idle'
)

const distanceText = computed(() =>
  place.value ? formatDistance(place.value.distance) : ''
)

let map = null
let marker = null
let disposed = false

function goPlaces() {
  router.push({ name: 'places' })
}

function booking() {
  toast.success('演示环境，预约功能即将上线')
}

onMounted(async () => {
  if (!place.value || !hasAmapKey) return
  try {
    const AMap = await loadAmap()
    if (disposed || !mapEl.value) return
    const center = [
      Number(place.value.lng) || 114.5149,
      Number(place.value.lat) || 38.0428
    ]
    map = new AMap.Map(mapEl.value, { zoom: 16, center })
    marker = new AMap.Marker({ position: center, map })
    mapStatus.value = 'ready'
  } catch {
    mapStatus.value = 'missing'
  }
})

onBeforeUnmount(() => {
  disposed = true
  if (map) {
    map.destroy()
    map = null
    marker = null
  }
})
</script>

<template>
  <div class="place-detail-page">
    <header class="detail-top">
      <div class="container detail-head">
        <button class="icon-btn" type="button" aria-label="返回附近场馆" @click="goPlaces">
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none">
            <path d="M12 4 6 10l6 6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <h1>{{ place?.name || '场馆详情' }}</h1>
        <span class="spacer" />
      </div>
    </header>

    <main class="container detail-main">
      <template v-if="place">
        <section v-if="mapStatus !== 'missing'" class="map-card">
          <div ref="mapEl" class="map-canvas" />
          <div v-if="mapStatus === 'loading'" class="map-loading">地图加载中…</div>
        </section>

        <section v-else class="tip-card">
          <div class="tip-icon">!</div>
          <h2>地图未配置</h2>
          <p>地图未配置，请在 .env.local 中填入 VITE_AMAP_KEY</p>
        </section>

        <section class="info-card">
          <div class="info-head">
            <h2>{{ place.name }}</h2>
            <span v-if="place.type" class="type-tag">{{ place.type }}</span>
          </div>
          <p class="info-address">{{ place.address || '地址暂缺' }}</p>
          <p class="info-distance">距离 {{ distanceText }}</p>
        </section>
      </template>

      <section v-else class="lost-card">
        <div class="tip-icon">!</div>
        <h2>场馆信息已失效</h2>
        <p>场馆信息已失效，请重新搜索</p>
        <button class="btn btn-primary btn-sm" type="button" @click="goPlaces">
          返回附近场馆
        </button>
      </section>
    </main>

    <div v-if="place" class="detail-actions">
      <div class="container actions-inner">
        <span class="actions-distance">距离 {{ distanceText }}</span>
        <!-- P6: 接 POST /api/booking，字段见 NEXT.md「P6 预告」 -->
        <button class="btn btn-primary" type="button" @click="booking">预约</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.place-detail-page {
  min-height: 100vh;
  padding-bottom: 104px;
}

.detail-top {
  padding: 14px 0;
}

.detail-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.detail-head h1 {
  flex: 1;
  margin: 0;
  overflow: hidden;
  font-size: 17px;
  font-weight: 800;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.spacer {
  width: 34px;
}

.detail-main {
  width: min(640px, calc(100% - 32px));
}

.map-card {
  position: relative;
  height: 240px;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: var(--surface-soft);
  box-shadow: var(--shadow-sm);
}

.map-canvas {
  width: 100%;
  height: 240px;
}

.map-loading {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--muted);
  font-size: 13px;
}

.info-card {
  margin-top: 12px;
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.info-head {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.info-head h2 {
  display: -webkit-box;
  margin: 0;
  overflow: hidden;
  font-size: 18px;
  line-height: 1.45;
  letter-spacing: -0.02em;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.type-tag {
  flex-shrink: 0;
  margin-top: 2px;
  padding: 2px 8px;
  border-radius: 999px;
  background: #eef1ec;
  color: var(--muted);
  font-size: 10px;
  font-weight: 700;
}

.info-address {
  margin: 10px 0 0;
  color: var(--ink-3);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.info-distance {
  margin: 8px 0 0;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
}

.detail-actions {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 30;
  padding: 10px 0 calc(12px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid rgba(224, 231, 220, 0.9);
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(14px);
}

.actions-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: min(640px, calc(100% - 32px));
}

.actions-distance {
  min-width: 0;
  overflow: hidden;
  color: var(--ink-3);
  font-size: 13px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.actions-inner .btn {
  flex-shrink: 0;
}

.tip-card,
.lost-card {
  padding: 34px 24px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
  text-align: center;
}

.tip-icon {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin: 0 auto 14px;
  border-radius: 18px;
  background: var(--brand-soft);
  color: var(--brand);
  font-size: 22px;
  font-weight: 800;
}

.tip-card h2,
.lost-card h2 {
  margin: 0 0 8px;
  font-size: 18px;
  font-weight: 800;
}

.tip-card p,
.lost-card p {
  margin: 0 0 16px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.lost-card {
  margin-top: 40px;
}

@media (max-width: 640px) {
  .detail-main,
  .actions-inner {
    width: calc(100% - 24px);
  }
}
</style>
