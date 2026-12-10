<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import { cancelBooking, getMyBookings } from '../api'
import { useToast } from '../composables/useToast'

const router = useRouter()
const toast = useToast()

const STATUS = {
  pending: { label: '待使用', cls: 'pending' },
  finished: { label: '已使用', cls: 'finished' },
  cancelled: { label: '已取消', cls: 'cancelled' }
}

const bookings = ref([])
const loading = ref(true)
const loadingMore = ref(false)
const hasMore = ref(false)
const confirmOpen = ref(false)
const cancelling = ref(null)
const cancelLoading = ref(false)

function statusOf(item) {
  return STATUS[item.status] || STATUS.pending
}

function pad(value) {
  return String(value).padStart(2, '0')
}

function formatBookingTime(value) {
  if (!value) return ''
  const date = new Date(value.replace(' ', 'T'))
  if (Number.isNaN(date.getTime())) return value
  const weekday = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][
    date.getDay()
  ]
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )} ${weekday} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

async function load() {
  loading.value = true
  try {
    const data = await getMyBookings({ limit: 20 })
    bookings.value = data.items
    hasMore.value = data.has_more
  } catch (error) {
    toast.error(error.message || '预约加载失败')
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  if (loadingMore.value || !bookings.value.length) return
  loadingMore.value = true
  try {
    const data = await getMyBookings({
      beforeId: bookings.value[bookings.value.length - 1].id,
      limit: 20
    })
    bookings.value = [...bookings.value, ...data.items]
    hasMore.value = data.has_more
  } catch (error) {
    toast.error(error.message || '加载失败')
  } finally {
    loadingMore.value = false
  }
}

function askCancel(item) {
  cancelling.value = item
  confirmOpen.value = true
}

async function confirmCancel() {
  if (!cancelling.value) return
  cancelLoading.value = true
  try {
    const data = await cancelBooking(cancelling.value.id)
    const target = bookings.value.find((item) => item.id === data.id)
    if (target) Object.assign(target, data)
    toast.success('已取消预约')
    confirmOpen.value = false
    cancelling.value = null
  } catch (error) {
    toast.error(error.message || '取消失败，请稍后重试')
  } finally {
    cancelLoading.value = false
  }
}

function goPlaces() {
  router.push({ name: 'places' })
}

onMounted(load)
</script>

<template>
  <div class="booking-page">
    <PageHeader title="我的预约" eyebrow="BOOKINGS" back @back="router.push({ name: 'home' })" />

    <main class="container booking-main">
      <div v-if="loading" class="booking-list">
        <div v-for="index in 3" :key="index" class="skeleton booking-skeleton" />
      </div>

      <template v-else>
        <div v-if="bookings.length" class="booking-list">
          <article v-for="item in bookings" :key="item.id" class="booking-card">
            <div class="card-head">
              <h2>{{ item.place_name }}</h2>
              <span :class="['status-tag', statusOf(item).cls]">
                {{ statusOf(item).label }}
              </span>
            </div>
            <p class="card-address">{{ item.place_address || '地址暂缺' }}</p>
            <p class="card-time">{{ formatBookingTime(item.booking_time) }}</p>
            <p v-if="item.remark" class="card-remark">备注：{{ item.remark }}</p>

            <div v-if="item.status === 'pending'" class="card-foot">
              <button class="btn btn-ghost btn-sm" type="button" @click="askCancel(item)">
                取消预约
              </button>
            </div>
          </article>

          <div class="more">
            <button
              v-if="hasMore"
              class="btn btn-ghost btn-sm"
              type="button"
              :disabled="loadingMore"
              @click="loadMore"
            >
              <span v-if="loadingMore" class="spinner dark" />
              {{ loadingMore ? '加载中' : '加载更多' }}
            </button>
            <p v-else class="end">已经看到全部预约了</p>
          </div>
        </div>

        <section v-else class="empty-card">
          <div class="empty-art">📅</div>
          <h2>还没有预约</h2>
          <p>去附近场馆看看，选一个合适的时间约起来。</p>
          <button class="btn btn-primary" type="button" @click="goPlaces">
            去附近场馆
          </button>
        </section>
      </template>
    </main>

    <ConfirmDialog
      :open="confirmOpen"
      :loading="cancelLoading"
      title="取消这条预约？"
      :message="`取消后无法恢复，确定取消「${cancelling?.place_name || ''}」的预约吗？`"
      confirm-text="取消预约"
      @confirm="confirmCancel"
      @cancel="confirmOpen = false"
    />
  </div>
</template>

<style scoped>
.booking-page {
  min-height: 100vh;
  padding-bottom: 24px;
}

.booking-main {
  width: min(640px, calc(100% - 32px));
}

.booking-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 4px;
}

.booking-skeleton {
  height: 148px;
  border-radius: var(--radius-card);
}

.booking-card {
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: #ffffff;
  box-shadow: var(--shadow-card);
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.card-head h2 {
  margin: 0;
  overflow-wrap: anywhere;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.status-tag {
  flex-shrink: 0;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 800;
}

.status-tag.pending {
  background: var(--brand-soft);
  color: var(--brand-deep);
}

.status-tag.finished {
  background: #eef1ec;
  color: var(--muted);
}

.status-tag.cancelled {
  background: var(--danger-soft);
  color: var(--danger);
}

.card-address {
  margin: 8px 0 0;
  color: var(--ink-3);
  font-size: 12.5px;
  line-height: 1.7;
}

.card-time {
  margin: 6px 0 0;
  color: var(--brand);
  font-size: 13px;
  font-weight: 800;
}

.card-remark {
  margin: 6px 0 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.card-foot {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.more {
  display: grid;
  place-items: center;
  padding: 8px 0 4px;
}

.more .spinner.dark {
  border-color: rgba(23, 105, 74, 0.2);
  border-top-color: var(--brand);
}

.end {
  margin: 0;
  color: var(--muted);
  font-size: 11.5px;
}

.empty-card {
  margin-top: 48px;
  padding: 0 20px;
  text-align: center;
}

.empty-art {
  display: grid;
  place-items: center;
  width: 74px;
  height: 74px;
  margin: 0 auto 18px;
  border-radius: 24px;
  background: var(--lime-soft);
  font-size: 30px;
}

.empty-card h2 {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.empty-card p {
  margin: 0 0 20px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

@container (max-width: 640px) {
  .booking-main {
    width: calc(100% - 32px);
  }
}
</style>
