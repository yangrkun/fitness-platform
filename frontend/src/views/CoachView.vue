<script setup>
import { onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import ConfirmDialog from '../components/ConfirmDialog.vue'
import UserAvatar from '../components/UserAvatar.vue'
import { getMyPlans, getPlanMarket, publishPlan } from '../api'
import { useToast } from '../composables/useToast'
import { fxPrice, fxWeekRange } from '../utils/fx'

const route = useRoute()
const router = useRouter()
const toast = useToast()

// 商城 Tab 带 ?tab=market 进来落在方案市场；其余情况默认我的方案
const activeTab = ref(route.query.tab === 'market' ? 'market' : 'my')

watch(
  () => route.query.tab,
  (value) => {
    activeTab.value = value === 'market' ? 'market' : 'my'
  }
)

function selectTab(tab) {
  activeTab.value = tab
  // 分栏切换同步到 URL，避免「商城」Tab 指向同地址时点不动
  if (route.query.tab !== tab) {
    router.replace({ query: { ...route.query, tab } })
  }
}

const myPlans = ref([])
const myLoading = ref(true)

const market = ref([])
const marketLoading = ref(true)
const marketLoadingMore = ref(false)
const marketHasMore = ref(false)

const publishOpen = ref(false)
const publishTarget = ref(null)
const publishError = ref('')
const publishing = ref(false)
const form = reactive({ title: '', summary: '', price: 0 })

const confirmOpen = ref(false)
const confirmTarget = ref(null)
const confirming = ref(false)

async function loadMyPlans() {
  myLoading.value = true
  try {
    const data = await getMyPlans()
    myPlans.value = data.items
  } catch (error) {
    toast.error(error.message || '我的方案加载失败')
  } finally {
    myLoading.value = false
  }
}

async function loadMarket({ beforeId = null } = {}) {
  if (beforeId) {
    marketLoadingMore.value = true
  } else {
    marketLoading.value = true
  }
  try {
    const data = await getPlanMarket({ beforeId, limit: 20 })
    market.value = beforeId ? [...market.value, ...data.items] : data.items
    marketHasMore.value = data.has_more
  } catch (error) {
    toast.error(error.message || '方案市场加载失败')
  } finally {
    marketLoading.value = false
    marketLoadingMore.value = false
  }
}

function loadMoreMarket() {
  if (marketLoadingMore.value || !marketHasMore.value || !market.value.length) return
  loadMarket({ beforeId: market.value[market.value.length - 1].id })
}

function onScroll() {
  if (activeTab.value !== 'market' || marketLoading.value || !marketHasMore.value) return
  const nearBottom =
    window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 260
  if (nearBottom) loadMoreMarket()
}

onMounted(() => {
  loadMyPlans()
  loadMarket()
  window.addEventListener('scroll', onScroll, { passive: true })
})

onUnmounted(() => {
  window.removeEventListener('scroll', onScroll)
})

function openMarket(item) {
  router.push({ name: 'coachPlan', params: { planId: item.id } })
}

function openPublish(plan) {
  publishTarget.value = plan
  const fallback = `${plan.project_name} ${fxWeekRange(plan.week_start)}`
  form.title = plan.title && plan.title !== '未命名方案' ? plan.title : fallback
  form.summary = ''
  form.price = Number(plan.price) || 0
  publishError.value = ''
  publishOpen.value = true
}

function closePublish() {
  if (!publishing.value) {
    publishOpen.value = false
  }
}

function validatePublish() {
  if (!form.title.trim()) return '请填写方案标题'
  if (form.title.trim().length > 60) return '方案标题不能超过 60 个字'
  if (form.summary.trim().length > 200) return '方案简介不能超过 200 字'
  const price = Number(form.price)
  if (!Number.isFinite(price) || price < 0 || price > 9999) {
    return '价格需在 0-9999 之间'
  }
  if (Math.abs(price * 100 - Math.round(price * 100)) > 1e-9) {
    return '价格最多两位小数'
  }
  return ''
}

async function submitPublish() {
  if (!publishTarget.value || publishing.value) return
  const message = validatePublish()
  if (message) {
    publishError.value = message
    return
  }

  publishing.value = true
  publishError.value = ''
  try {
    const card = await publishPlan(publishTarget.value.plan_id, {
      title: form.title.trim(),
      summary: form.summary.trim(),
      price: Number(form.price),
      is_public: true
    })
    publishTarget.value.is_public = true
    publishTarget.value.title = card.title
    publishTarget.value.price = card.price
    publishTarget.value.exercise_count = card.exercise_count
    publishOpen.value = false
    toast.success('已发布到方案市场')
    loadMarket()
  } catch (error) {
    publishError.value = error.message || '发布失败，请稍后重试'
  } finally {
    publishing.value = false
  }
}

function askUnpublish(plan) {
  confirmTarget.value = plan
  confirmOpen.value = true
}

function cancelUnpublish() {
  if (!confirming.value) {
    confirmOpen.value = false
    confirmTarget.value = null
  }
}

async function confirmUnpublish() {
  if (!confirmTarget.value || confirming.value) return
  confirming.value = true
  try {
    await publishPlan(confirmTarget.value.plan_id, { is_public: false })
    confirmTarget.value.is_public = false
    toast.success('已下架')
    confirmOpen.value = false
    confirmTarget.value = null
    loadMarket()
  } catch (error) {
    toast.error(error.message || '下架失败，请稍后重试')
  } finally {
    confirming.value = false
  }
}
</script>

<template>
  <div class="coach-page">
    <header class="coach-top">
      <div class="container">
        <p class="eyebrow">SHOP</p>
        <h1>商城</h1>
        <p class="coach-sub">教练方案 · 演示环境不支持真实支付</p>
      </div>
    </header>

    <main class="container coach-main">
      <div class="segmented" role="tablist" aria-label="教练内容">
        <button
          type="button"
          :class="['seg', { active: activeTab === 'my' }]"
          @click="selectTab('my')"
        >
          我的方案
        </button>
        <button
          type="button"
          :class="['seg', { active: activeTab === 'market' }]"
          @click="selectTab('market')"
        >
          方案市场
        </button>
      </div>

      <template v-if="activeTab === 'my'">
        <div v-if="myLoading" class="skeleton-list">
          <div v-for="index in 3" :key="index" class="skeleton mine-skeleton" />
        </div>

        <div v-else-if="myPlans.length" class="mine-list">
          <article v-for="plan in myPlans" :key="plan.plan_id" class="mine-card">
            <div class="mine-info">
              <strong>{{ plan.project_name }}</strong>
              <p>{{ fxWeekRange(plan.week_start) }} · {{ plan.exercise_count }} 个动作</p>
            </div>
            <div class="mine-side">
              <span :class="['tag', { private: !plan.is_public }]">
                {{ plan.is_public ? '已公开' : '未公开' }}
              </span>
              <button
                v-if="plan.is_public"
                class="btn btn-ghost btn-sm"
                type="button"
                title="取消公开，方案市场里将不再显示"
                @click="askUnpublish(plan)"
              >
                下架
              </button>
              <button
                v-else
                class="btn btn-primary btn-sm"
                type="button"
                @click="openPublish(plan)"
              >
                发布
              </button>
            </div>
          </article>
        </div>

        <section v-else class="empty-panel">
          <div class="empty-art">✳</div>
          <h2>你还没有训练计划</h2>
          <p>先创建一个项目并生成一周计划，再回来把它发布成方案。</p>
          <router-link class="btn btn-primary btn-sm" :to="{ name: 'projects' }">
            去项目列表
          </router-link>
        </section>
      </template>

      <template v-else>
        <div v-if="marketLoading" class="skeleton-list">
          <div v-for="index in 3" :key="index" class="skeleton market-skeleton" />
        </div>

        <div v-else-if="market.length" class="market-list">
          <button
            v-for="item in market"
            :key="item.id"
            class="market-card"
            type="button"
            @click="openMarket(item)"
          >
            <div class="market-head">
              <strong>{{ item.title }}</strong>
              <span class="market-price">{{ fxPrice(item.price) }}</span>
            </div>
            <p class="market-summary">{{ item.summary }}</p>
            <div class="market-author">
              <UserAvatar :name="item.author_nickname" :src="item.author_avatar" :size="30" />
              <span>{{ item.author_nickname }}</span>
            </div>
            <div class="market-foot">
              <span>{{ item.exercise_count }} 个动作</span>
              <span>已解锁 {{ item.copied_count }} 次</span>
            </div>
          </button>

          <div class="market-more">
            <span v-if="marketLoadingMore" class="spinner dark" />
            <span v-else-if="marketHasMore" class="market-more-text">继续下滑加载更多</span>
            <span v-else class="market-more-text">已经看到最后一条了</span>
          </div>
        </div>

        <section v-else class="empty-panel">
          <div class="empty-art">✳</div>
          <h2>还没有人发布方案</h2>
          <p>把你的周计划发布出来，别人就能一键复制去练。</p>
          <button class="btn btn-primary btn-sm" type="button" @click="selectTab('my')">
            去发布第一个
          </button>
        </section>
      </template>
    </main>

    <Teleport to="body">
      <div v-if="publishOpen" class="overlay" @click.self="closePublish">
        <div class="modal" role="dialog" aria-modal="true" aria-label="发布方案">
          <header class="modal-head">
            <div>
              <p class="eyebrow">PUBLISH</p>
              <h2>发布方案</h2>
              <p class="modal-sub">
                {{ publishTarget?.project_name }} · {{ fxWeekRange(publishTarget?.week_start) }}
              </p>
            </div>
            <button class="icon-btn" type="button" aria-label="关闭" @click="closePublish">✕</button>
          </header>

          <form class="modal-form" @submit.prevent="submitPublish">
            <div class="modal-body">
            <div class="field">
              <span>标题</span>
              <input
                v-model="form.title"
                class="input"
                type="text"
                maxlength="60"
                placeholder="例：新手 3 天全身起步"
              />
            </div>

            <div class="field">
              <span>简介</span>
              <textarea
                v-model="form.summary"
                class="textarea"
                maxlength="200"
                rows="3"
                placeholder="一句话说明适合谁、用什么器械"
              />
              <small class="field-count">{{ form.summary.length }}/200</small>
            </div>

            <div class="field">
              <span>价格（元）</span>
              <div class="price-box">
                <span>¥</span>
                <input
                  v-model.number="form.price"
                  type="number"
                  min="0"
                  max="9999"
                  step="0.01"
                  placeholder="0"
                />
              </div>
              <small class="field-count">填 0 表示免费</small>
            </div>

            <p v-if="publishError" class="form-error">{{ publishError }}</p>
            </div>

            <footer class="modal-foot">
              <button class="btn btn-ghost" type="button" :disabled="publishing" @click="closePublish">
                取消
              </button>
              <button class="btn btn-primary" type="submit" :disabled="publishing">
                {{ publishing ? '发布中…' : '发布' }}
              </button>
            </footer>
          </form>
        </div>
      </div>
    </Teleport>

    <ConfirmDialog
      :open="confirmOpen"
      :loading="confirming"
      title="下架这个方案？"
      message="下架后方案市场里将不再显示，已解锁的用户不受影响，标题和价格会保留。"
      confirm-text="确认下架"
      @confirm="confirmUnpublish"
      @cancel="cancelUnpublish"
    />
  </div>
</template>

<style scoped>
.coach-page {
  min-height: 100vh;
  padding-bottom: 24px;
}

.coach-top {
  padding: 26px 0 14px;
}

.coach-top h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.035em;
}

.coach-sub {
  margin: 8px 0 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.coach-main {
  width: min(640px, calc(100% - 32px));
}

.segmented {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.seg {
  padding: 9px 18px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 13px;
  font-weight: 800;
  cursor: pointer;
  transition: background-color 0.18s ease, color 0.18s ease;
}

.seg.active {
  background: var(--brand);
  color: #ffffff;
}

.skeleton-list {
  display: grid;
  gap: 12px;
  margin-top: 16px;
}

.mine-skeleton {
  height: 86px;
  border: 1px solid var(--line);
  border-radius: 18px;
}

.market-skeleton {
  height: 158px;
  border: 1px solid var(--line);
  border-radius: 20px;
}

.mine-list,
.market-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 16px;
}

.mine-card {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 14px;
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.mine-info {
  min-width: 0;
}

.mine-info strong {
  display: block;
  overflow: hidden;
  font-size: 15px;
  letter-spacing: -0.01em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mine-info p {
  margin: 6px 0 0;
  color: var(--muted);
  font-size: 12.5px;
}

.mine-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
}

.tag.private {
  background: #eef1ec;
  color: var(--ink-3);
}

.market-card {
  display: block;
  width: 100%;
  padding: 16px 18px 14px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
  text-align: left;
  cursor: pointer;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.market-card:hover {
  transform: translateY(-1px);
  box-shadow: 0 16px 36px rgba(19, 32, 25, 0.08);
}

.market-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.market-head strong {
  font-size: 16px;
  letter-spacing: -0.02em;
}

.market-price {
  flex-shrink: 0;
  color: var(--brand);
  font-size: 14px;
  font-weight: 800;
}

.market-summary {
  display: -webkit-box;
  margin: 8px 0 12px;
  overflow: hidden;
  color: var(--ink-3);
  font-size: 13px;
  line-height: 1.65;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.market-author {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 700;
}

.market-foot {
  display: flex;
  justify-content: space-between;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
  color: var(--muted);
  font-size: 11.5px;
}

.market-more {
  display: grid;
  place-items: center;
  padding: 12px 0 4px;
}

.market-more-text {
  color: var(--muted);
  font-size: 11.5px;
}

.empty-panel {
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
  color: var(--brand);
  font-size: 30px;
}

.empty-panel h2 {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.empty-panel p {
  margin: 0 0 20px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

/* ---------- 发布弹窗 ---------- */
.overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(8, 24, 16, 0.52);
  backdrop-filter: blur(6px);
}

.modal {
  display: flex;
  flex-direction: column;
  width: min(560px, 100%);
  max-height: 92vh;
  overflow: hidden;
  border-radius: 28px;
  background: #ffffff;
  box-shadow: 0 30px 80px rgba(8, 24, 16, 0.3);
}

.modal-form {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.modal-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  padding: 26px 28px 0;
}

.modal-head h2 {
  margin: 0 0 6px;
  font-size: 24px;
  letter-spacing: -0.03em;
}

.modal-sub {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
}

.modal-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 18px;
  min-height: 0;
  padding: 24px 28px 18px;
  overflow-y: auto;
}

.modal-foot {
  display: flex;
  flex-shrink: 0;
  justify-content: flex-end;
  gap: 12px;
  padding: 18px 28px 22px;
  border-top: 1px solid var(--line);
  background: var(--surface-soft);
}

.field-count {
  align-self: flex-end;
  color: var(--muted);
  font-size: 11px;
}

.price-box {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface-soft);
}

.price-box > span {
  color: var(--ink-3);
  font-weight: 800;
}

.price-box input {
  flex: 1;
  padding: 12px 0;
  border: none;
  background: transparent;
  font-size: 14px;
  outline: none;
}

@container (max-width: 640px) {
  .coach-top {
    padding-top: 20px;
  }

  .coach-top h1 {
    font-size: 25px;
  }

  .overlay {
    align-items: flex-end;
    padding: 12px;
  }

  .modal {
    max-height: 92vh;
    border-radius: 24px;
  }

  .modal-head {
    padding: 22px 20px 0;
  }

  .modal-body {
    padding: 20px 20px 16px;
  }

  .modal-foot {
    padding: 16px 20px 20px;
  }
}
</style>
