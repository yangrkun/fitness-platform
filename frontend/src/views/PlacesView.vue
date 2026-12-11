<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import PageHeader from '../components/PageHeader.vue'
import { filterPois, formatDistance } from '../utils/geo'
import { hasAmapKey, loadAmap } from '../utils/amap'

const router = useRouter()

const DEFAULT_LOCATION = { lng: 114.5149, lat: 38.0428 }

const TYPES = [
  { key: 'gym', label: '健身房', keyword: '健身房' },
  { key: 'park', label: '公园', keyword: '公园' }
]

const mapEl = ref(null)
const mapStatus = ref(hasAmapKey ? 'loading' : 'missing')
const activeType = ref('gym')
const usingDefault = ref(false)
const location = ref({ ...DEFAULT_LOCATION })
const places = ref([])
const listStatus = ref('loading')

let AMapRef = null
let map = null
let marker = null
let placeSearch = null
let disposed = false

// 32px 自定义标记：主色圆 + 3px 白描边 + 中心白点，不依赖图片素材。
const MARKER_HTML =
  '<div style="width:32px;height:32px;box-sizing:border-box;border-radius:50%;background:#17694a;border:3px solid #ffffff;box-shadow:0 2px 8px rgba(12,61,42,0.35);display:flex;align-items:center;justify-content:center;"><span style="width:8px;height:8px;border-radius:50%;background:#ffffff;"></span></div>'

function updateMapCenter() {
  if (!map || !marker) return
  const center = [location.value.lng, location.value.lat]
  map.setCenter(center)
  marker.setPosition(center)
}

function locate() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      usingDefault.value = true
      resolve()
      return
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        location.value = {
          lng: position.coords.longitude,
          lat: position.coords.latitude
        }
        usingDefault.value = false
        updateMapCenter()
        resolve()
      },
      () => {
        usingDefault.value = true
        resolve()
      },
      { timeout: 8000, enableHighAccuracy: false }
    )
  })
}

function firstText(value) {
  if (Array.isArray(value)) return String(value[0] || '')
  return String(value || '')
}

function firstTel(value) {
  // 高德部分场馆返回 "号码1;号码2"，只取第一个用于 tel: 链接
  return firstText(value).split(';')[0].trim()
}

function normalizePoi(poi) {
  const lng = Number(poi.location?.lng) || 0
  const lat = Number(poi.location?.lat) || 0
  return {
    id: poi.id || `${lng},${lat},${poi.name || ''}`,
    name: poi.name || '未命名场馆',
    address: poi.address || '',
    type: (poi.type || '').split(';')[0],
    distance: Number(poi.distance) || 0,
    lng,
    lat,
    // 营业时间/电话一起带到详情页；高德没返回就存空字符串
    biz_time: firstText(poi.biz_time),
    tel: firstTel(poi.tel)
  }
}

function searchNearby(keyword) {
  return new Promise((resolve, reject) => {
    if (!placeSearch) {
      // extensions: all 才会返回 tel / biz_time 等扩展字段，详情页要用
      placeSearch = new AMapRef.PlaceSearch({
        pageSize: 20,
        pageIndex: 1,
        extensions: 'all'
      })
    }
    placeSearch.searchNearBy(
      keyword,
      [location.value.lng, location.value.lat],
      5000,
      (status, result) => {
        if (status === 'complete') {
          resolve(result?.poiList?.pois || [])
          return
        }
        if (status === 'no_data') {
          resolve([])
          return
        }
        reject(new Error(`AMAP_SEARCH_${status}`))
      }
    )
  })
}

async function search() {
  if (!AMapRef) return
  const type = TYPES.find((item) => item.key === activeType.value) || TYPES[0]
  listStatus.value = 'loading'
  places.value = []
  try {
    const pois = await searchNearby(type.keyword)
    places.value = filterPois(pois, activeType.value).map(normalizePoi)
    listStatus.value = places.value.length ? 'ready' : 'empty'
  } catch {
    listStatus.value = 'error'
  }
}

function switchType(key) {
  if (activeType.value === key) return
  activeType.value = key
  search()
}

function retrySearch() {
  search()
}

function openPlace(place) {
  router.push({
    name: 'placeDetail',
    params: { id: place.id },
    // 展开成普通对象：reactive Proxy 不能被 history.pushState 克隆
    state: { place: { ...place } }
  })
}

async function init() {
  if (!hasAmapKey) return
  try {
    AMapRef = await loadAmap()
  } catch {
    mapStatus.value = 'missing'
    return
  }
  if (disposed || !mapEl.value) return

  map = new AMapRef.Map(mapEl.value, {
    zoom: 13,
    center: [location.value.lng, location.value.lat]
  })
  marker = new AMapRef.Marker({
    position: [location.value.lng, location.value.lat],
    map,
    content: MARKER_HTML,
    offset: new AMapRef.Pixel(-16, -16)
  })
  mapStatus.value = 'ready'

  await locate()
  await search()
}

onMounted(init)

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
  <div class="places-page">
    <PageHeader title="场地">
      <template #actions>
        <button
          class="btn btn-ghost btn-sm"
          type="button"
          @click="router.push({ name: 'booking' })"
        >
          我的预约
        </button>
      </template>
    </PageHeader>

    <main v-if="mapStatus === 'missing'" class="container places-main">
      <p class="eyebrow">PLACES</p>
      <section class="tip-card">
        <div class="tip-icon">!</div>
        <h2>地图未配置</h2>
        <p>地图未配置，请在 .env.local 中填入 VITE_AMAP_KEY</p>
      </section>
    </main>

    <main v-else class="container places-main">
      <p class="eyebrow">PLACES</p>
      <p v-if="usingDefault" class="location-hint">已使用默认位置</p>

      <section class="map-card">
        <div ref="mapEl" class="map-canvas" />
        <div v-if="mapStatus === 'loading'" class="map-loading">地图加载中…</div>
      </section>

      <div class="type-chips" role="tablist" aria-label="场馆类型">
        <button
          v-for="item in TYPES"
          :key="item.key"
          type="button"
          :class="['type-chip', { active: activeType === item.key }]"
          @click="switchType(item.key)"
        >
          {{ item.label }}
        </button>
      </div>

      <section class="place-list">
        <div v-if="listStatus === 'loading'" class="place-skeletons">
          <div v-for="index in 3" :key="index" class="skeleton place-skeleton" />
        </div>

        <div v-else-if="listStatus === 'error'" class="list-state">
          <p class="state-title">场馆加载失败，请稍后重试</p>
          <button class="btn btn-ghost btn-sm" type="button" @click="retrySearch">
            重试
          </button>
        </div>

        <div v-else-if="listStatus === 'empty'" class="list-state">
          <p class="state-title">附近 5 公里内没有找到场馆</p>
          <p class="state-sub">换个类型试试</p>
        </div>

        <template v-else>
          <button
            v-for="place in places"
            :key="place.id"
            class="place-item"
            type="button"
            @click="openPlace(place)"
          >
            <div class="place-main">
              <div class="place-title-row">
                <strong>{{ place.name }}</strong>
                <span v-if="place.type" class="type-tag">{{ place.type }}</span>
              </div>
              <p class="place-address">{{ place.address || '地址暂缺' }}</p>
            </div>
            <span class="place-distance">{{ formatDistance(place.distance) }}</span>
          </button>
        </template>
      </section>
    </main>
  </div>
</template>

<style scoped>
.places-page {
  min-height: 100vh;
  padding-bottom: 32px;
}

.places-top {
  padding: 14px 0;
}

.places-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.places-head h1 {
  flex: 1;
  margin: 0;
  font-size: 17px;
  font-weight: 800;
}

.spacer {
  width: 34px;
}

.places-main {
  width: min(640px, calc(100% - 32px));
}

.location-hint {
  margin: 0 0 10px;
  color: var(--muted);
  font-size: 11.5px;
}

.map-card {
  position: relative;
  height: 240px;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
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

.type-chips {
  display: flex;
  gap: 8px;
  margin: 14px 0 12px;
}

.type-chip {
  padding: 8px 18px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  color: var(--ink-3);
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
  transition: background-color 0.18s ease, color 0.18s ease, border-color 0.18s ease;
}

.type-chip.active {
  border-color: var(--brand);
  background: var(--brand);
  color: #ffffff;
}

.place-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.place-skeletons {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.place-skeleton {
  height: 78px;
  border: 1px solid var(--line);
  border-radius: 18px;
}

.place-item {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
  text-align: left;
  cursor: pointer;
}

.place-main {
  flex: 1;
  min-width: 0;
}

.place-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.place-title-row strong {
  display: -webkit-box;
  min-width: 0;
  overflow: hidden;
  font-size: 14.5px;
  line-height: 1.4;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.type-tag {
  flex-shrink: 0;
  padding: 2px 7px;
  border-radius: 999px;
  background: #eef1ec;
  color: var(--muted);
  font-size: 10px;
  font-weight: 700;
}

.place-address {
  margin: 5px 0 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.place-distance {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 12.5px;
  font-weight: 800;
}

.list-state {
  padding: 34px 18px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-card);
  text-align: center;
}

.state-title {
  margin: 0 0 12px;
  color: var(--ink-3);
  font-size: 13.5px;
  font-weight: 700;
}

.state-sub {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

.tip-card {
  padding: 34px 24px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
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

.tip-card h2 {
  margin: 0 0 8px;
  font-size: 18px;
  font-weight: 800;
}

.tip-card p {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

@container (max-width: 640px) {
  .places-main {
    width: calc(100% - 24px);
  }
}
</style>
