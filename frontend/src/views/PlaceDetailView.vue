<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { createBooking } from '../api'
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

const businessHint = computed(() => {
  if (!place.value) return ''
  return place.value.biz_time || place.value.tel
    ? '营业信息见下方'
    : '暂无营业信息'
})

// 32px 自定义标记：主色圆 + 3px 白描边 + 中心白点，不依赖图片素材。
const MARKER_HTML =
  '<div style="width:32px;height:32px;box-sizing:border-box;border-radius:50%;background:#17694a;border:3px solid #ffffff;box-shadow:0 2px 8px rgba(12,61,42,0.35);display:flex;align-items:center;justify-content:center;"><span style="width:8px;height:8px;border-radius:50%;background:#ffffff;"></span></div>'

const bookingOpen = ref(false)
const booked = ref(false)
const bookingTime = ref('')
const bookingRemark = ref('')
const minBookingTime = ref('')
const bookingError = ref('')
const submitting = ref(false)

let map = null
let marker = null
let disposed = false

function goPlaces() {
  router.push({ name: 'places' })
}

function pad(value) {
  return String(value).padStart(2, '0')
}

function toInputValue(date) {
  return [
    date.getFullYear(),
    pad(date.getMonth() + 1),
    pad(date.getDate())
  ].join('-') + `T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function openBooking() {
  if (booked.value) return
  const min = new Date(Date.now() + 30 * 60 * 1000)
  minBookingTime.value = toInputValue(min)
  bookingTime.value = minBookingTime.value
  bookingError.value = ''
  bookingOpen.value = true
}

function closeBooking() {
  if (submitting.value) return
  bookingOpen.value = false
}

async function submitBooking() {
  if (!place.value) return
  if (!bookingTime.value) {
    bookingError.value = '请选择预约时间'
    return
  }
  const selected = new Date(bookingTime.value)
  const min = new Date(minBookingTime.value || Date.now() + 30 * 60 * 1000)
  if (Number.isNaN(selected.getTime()) || selected < min) {
    bookingError.value = '预约时间需在 30 分钟之后'
    return
  }

  submitting.value = true
  bookingError.value = ''
  try {
    await createBooking({
      place_id: place.value.id,
      place_name: place.value.name,
      place_address: place.value.address || '',
      place_lng: place.value.lng || null,
      place_lat: place.value.lat || null,
      booking_time: bookingTime.value,
      remark: bookingRemark.value.trim()
    })
    booked.value = true
    bookingOpen.value = false
    toast.success('预约成功，可在「场地 · 我的预约」查看')
  } catch (error) {
    bookingError.value = error.message || '预约失败，请稍后重试'
  } finally {
    submitting.value = false
  }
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
    marker = new AMap.Marker({
      position: center,
      map,
      content: MARKER_HTML,
      offset: new AMap.Pixel(-16, -16)
    })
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
          <p class="info-distance">
            距你 {{ distanceText }} · {{ place.type || '运动场馆' }}
          </p>
        </section>

        <section class="venue-info-card">
          <h3>场馆信息</h3>
          <div class="venue-row">
            <span class="venue-label">营业时间</span>
            <span class="venue-value">{{ place.biz_time || '暂无营业时间' }}</span>
          </div>
          <div class="venue-row">
            <span class="venue-label">电话</span>
            <a v-if="place.tel" class="venue-value venue-link" :href="`tel:${place.tel}`">
              {{ place.tel }}
            </a>
            <span v-else class="venue-value muted">暂无电话</span>
          </div>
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
        <span class="actions-distance">{{ businessHint }}</span>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="booked"
          @click="openBooking"
        >
          {{ booked ? '已预约' : '预约' }}
        </button>
      </div>
    </div>

    <div v-if="bookingOpen" class="modal-backdrop" @click.self="closeBooking">
      <section
        class="booking-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="booking-title"
      >
        <p class="eyebrow">BOOKING</p>
        <h2 id="booking-title">预约场馆</h2>
        <p class="booking-place">{{ place?.name }}</p>

        <label class="booking-field">
          <span>预约时间</span>
          <input
            v-model="bookingTime"
            class="input"
            type="datetime-local"
            :min="minBookingTime"
          />
        </label>

        <label class="booking-field">
          <span>备注（选填，最多 100 字）</span>
          <input
            v-model="bookingRemark"
            class="input"
            type="text"
            maxlength="100"
            placeholder="例如：带毛巾、想上团课"
          />
        </label>

        <p v-if="bookingError" class="booking-error">{{ bookingError }}</p>

        <div class="booking-actions">
          <button
            class="btn btn-ghost"
            type="button"
            :disabled="submitting"
            @click="closeBooking"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="submitting"
            @click="submitBooking"
          >
            <span v-if="submitting" class="spinner" />
            {{ submitting ? '提交中…' : '确认预约' }}
          </button>
        </div>
      </section>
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

.venue-info-card {
  margin-top: 12px;
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
}

.venue-info-card h3 {
  margin: 0 0 6px;
  font-size: 14px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.venue-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 8px 0;
}

.venue-row + .venue-row {
  border-top: 1px solid #f1f4ee;
}

.venue-label {
  flex-shrink: 0;
  color: var(--muted);
  font-size: 12.5px;
}

.venue-value {
  min-width: 0;
  color: var(--ink-3);
  font-size: 13px;
  text-align: right;
  overflow-wrap: anywhere;
}

.venue-link {
  color: var(--brand);
  font-weight: 800;
  text-decoration: none;
}

.venue-value.muted {
  color: var(--muted);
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

.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(18, 28, 22, 0.45);
  animation: backdrop-in 0.18s ease both;
}

.booking-modal {
  width: min(420px, 100%);
  max-height: calc(100vh - 40px);
  overflow-y: auto;
  padding: 22px;
  border-radius: 22px;
  background: #ffffff;
  box-shadow: 0 24px 60px rgba(16, 40, 28, 0.28);
  animation: modal-in 0.22s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.booking-modal h2 {
  margin: 0;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.booking-place {
  margin: 6px 0 18px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.booking-field {
  display: grid;
  gap: 6px;
  margin-bottom: 14px;
}

.booking-field span {
  color: var(--ink-3);
  font-size: 12.5px;
  font-weight: 700;
}

.booking-field .input {
  width: 100%;
}

.booking-error {
  margin: 0 0 12px;
  color: var(--danger);
  font-size: 12.5px;
  line-height: 1.6;
}

.booking-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 4px;
}

@keyframes backdrop-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes modal-in {
  from {
    opacity: 0;
    transform: translateY(14px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

@container (max-width: 640px) {
  .detail-main,
  .actions-inner {
    width: calc(100% - 24px);
  }
}
</style>
