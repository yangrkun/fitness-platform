<script setup>
import { computed, reactive, ref, watch } from 'vue'

import { createPost, uploadImage } from '../api'
import { useToast } from '../composables/useToast'

const props = defineProps({
  open: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'published'])
const toast = useToast()

const MAX_IMAGES = 9
const MAX_CHARS = 1000
const MAX_MB = 5

const content = ref('')
const images = ref([])
const submitting = ref(false)
const fileInput = ref(null)
let seq = 0

const uploading = computed(() => images.value.some((item) => item.loading))
const canSubmit = computed(
  () => !submitting.value && !uploading.value && (content.value.trim() || images.value.length)
)
const remaining = computed(() => MAX_CHARS - content.value.length)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    content.value = ''
    images.value = []
    submitting.value = false
  }
)

function close() {
  if (submitting.value) return
  emit('close')
}

function pickFiles() {
  if (images.value.length >= MAX_IMAGES) {
    toast.error(`最多 ${MAX_IMAGES} 张图片`)
    return
  }
  fileInput.value?.click()
}

async function onFiles(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  for (const file of files) {
    if (images.value.length >= MAX_IMAGES) {
      toast.error(`最多 ${MAX_IMAGES} 张图片`)
      break
    }
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
      toast.error('仅支持 JPG / PNG / WEBP 图片')
      continue
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      toast.error(`单张图片不能超过 ${MAX_MB}MB`)
      continue
    }
    // 必须用 reactive：直接 push 原始对象再改属性不会触发更新，uploading 会永远为 true
    const item = reactive({ id: ++seq, url: '', loading: true })
    images.value.push(item)
    try {
      const data = await uploadImage(file)
      item.url = data.url
    } catch (error) {
      images.value = images.value.filter((row) => row.id !== item.id)
      toast.error(error.message || '图片上传失败')
    } finally {
      item.loading = false
    }
  }
}

function removeImage(item) {
  images.value = images.value.filter((row) => row.id !== item.id)
}

async function submit() {
  if (submitting.value) return
  if (uploading.value) {
    toast.error('图片还在上传，请稍等')
    return
  }
  const text = content.value.trim()
  if (!text && !images.value.length) {
    toast.error('写点什么，或者配一张图')
    return
  }

  submitting.value = true
  try {
    const post = await createPost({
      content: text,
      images: images.value.map((item) => item.url).filter(Boolean)
    })
    toast.success('已发布')
    emit('published', post)
    emit('close')
  } catch (error) {
    toast.error(error.message || '发布失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="composer">
      <div v-if="open" class="composer-mask" @click.self="close">
        <section class="composer" role="dialog" aria-label="发布动态">
          <header class="composer-head">
            <div>
              <p class="eyebrow">NEW POST</p>
              <h2>分享今天的训练</h2>
            </div>
            <button class="icon-btn" type="button" aria-label="关闭" @click="close">
              <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
                <path d="m5 5 10 10M15 5 5 15" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
              </svg>
            </button>
          </header>

          <div class="composer-body">
            <textarea
              v-model="content"
              class="textarea composer-text"
              :maxlength="MAX_CHARS"
              rows="5"
              placeholder="今天练了什么？状态怎么样？有没有想分享的动作心得…"
            />

          <div class="composer-tools">
            <span :class="['counter', { warn: remaining < 100 }]">{{ content.length }}/{{ MAX_CHARS }}</span>
            <button class="btn btn-ghost btn-sm" type="button" @click="pickFiles">
              <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
                <rect x="2.8" y="4" width="14.4" height="12" rx="3" stroke="currentColor" stroke-width="1.5" />
                <circle cx="7.4" cy="8.2" r="1.4" fill="currentColor" />
                <path d="m4.5 14.5 3.7-3.6 2.6 2.4 2.3-2 2.4 2.2" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" />
              </svg>
              图片 {{ images.length }}/{{ MAX_IMAGES }}
            </button>
            <input
              ref="fileInput"
              class="file-input"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              @change="onFiles"
            />
          </div>

            <div v-if="images.length" class="preview-grid">
              <div v-for="item in images" :key="item.id" class="preview">
                <img v-if="item.url" :src="item.url" alt="" />
                <span v-else class="spinner dark" />
                <button type="button" class="remove" aria-label="移除图片" @click="removeImage(item)">×</button>
              </div>
            </div>
          </div>

          <footer class="composer-foot">
            <span class="hint">发布后所有训练者都能看到</span>
            <div class="foot-actions">
              <button class="btn btn-ghost btn-sm" type="button" :disabled="submitting" @click="close">取消</button>
              <button class="btn btn-primary btn-sm" type="button" :disabled="!canSubmit" @click="submit">
                <span v-if="submitting" class="spinner" />
                {{ submitting ? '发布中' : '发布' }}
              </button>
            </div>
          </footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.composer-mask {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(12, 30, 22, 0.42);
  backdrop-filter: blur(4px);
}

.composer {
  display: flex;
  flex-direction: column;
  width: min(560px, 100%);
  max-height: 92vh;
  overflow: hidden;
  border-radius: 24px;
  background: #ffffff;
  box-shadow: var(--shadow-lg);
}

.composer-head {
  display: flex;
  flex-shrink: 0;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 22px 22px 0;
}

.composer-body {
  flex: 1;
  min-height: 0;
  padding: 0 22px;
  overflow-y: auto;
}

.composer-head .eyebrow {
  margin-bottom: 5px;
}

.composer-head h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.composer-text {
  margin-top: 16px;
  min-height: 128px;
}

.composer-tools {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
}

.counter {
  color: var(--muted);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
}

.counter.warn {
  color: var(--danger);
  font-weight: 700;
}

.composer-tools .btn {
  margin-left: auto;
}

.file-input {
  display: none;
}

.preview-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.preview {
  position: relative;
  display: grid;
  place-items: center;
  aspect-ratio: 1 / 1;
  overflow: hidden;
  border-radius: 12px;
  background: var(--surface-soft);
}

.preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.preview .remove {
  position: absolute;
  top: 4px;
  right: 4px;
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border: none;
  border-radius: 50%;
  background: rgba(12, 30, 22, 0.62);
  color: #ffffff;
  font-size: 15px;
  line-height: 1;
}

.spinner.dark {
  border-color: rgba(23, 105, 74, 0.2);
  border-top-color: var(--brand);
}

.composer-foot {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 22px 20px;
  border-top: 1px dashed var(--line);
}

.hint {
  color: var(--muted);
  font-size: 11.5px;
}

.foot-actions {
  display: flex;
  gap: 8px;
}

.composer-enter-active,
.composer-leave-active {
  transition: opacity 0.18s ease;
}

.composer-enter-active .composer,
.composer-leave-active .composer {
  transition: transform 0.2s ease;
}

.composer-enter-from,
.composer-leave-to {
  opacity: 0;
}

.composer-enter-from .composer,
.composer-leave-to .composer {
  transform: translateY(10px) scale(0.98);
}

@container (max-width: 640px) {
  .composer-mask {
    align-items: end;
    padding: 0;
  }

  .composer {
    width: 100%;
    max-height: 92vh;
    border-radius: 22px 22px 0 0;
  }

  .composer-head {
    padding: 18px 16px 0;
  }

  .composer-body {
    padding: 0 16px;
  }

  .composer-foot {
    padding: 14px 16px calc(16px + env(safe-area-inset-bottom, 0px));
  }
}
</style>