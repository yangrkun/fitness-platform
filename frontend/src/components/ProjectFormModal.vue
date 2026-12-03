<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'

const props = defineProps({
  open: { type: Boolean, default: false },
  project: { type: Object, default: null },
  loading: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'submit'])

const nameInput = ref(null)
const error = ref('')

const form = reactive(freshForm())

const editing = computed(() => Boolean(props.project?.id))

function freshForm() {
  return {
    project_name: '',
    goal: '',
    height: '',
    weight: '',
    age: '',
    gender: '男',
    fit_level: '新手',
    injury: '',
    equipment: '',
    week_train_days: 3,
    diet_taboo: ''
  }
}

function fillForm() {
  const project = props.project
  Object.assign(
    form,
    freshForm(),
    project
      ? {
          project_name: project.project_name || '',
          goal: project.goal || '',
          height: project.height ?? '',
          weight: project.weight ?? '',
          age: project.age ?? '',
          gender: project.gender || '男',
          fit_level: project.fit_level || '新手',
          injury: project.injury || '',
          equipment: project.equipment || '',
          week_train_days: project.week_train_days ?? 3,
          diet_taboo: project.diet_taboo || ''
        }
      : {}
  )
  error.value = ''
  nextTick(() => nameInput.value?.focus())
}

watch(
  [() => props.open, () => props.project],
  ([isOpen]) => {
    if (isOpen) {
      fillForm()
    }
  }
)

function close() {
  if (!props.loading) {
    emit('close')
  }
}

function validate() {
  if (!form.project_name.trim()) return '请填写项目名称'
  if (!form.goal.trim()) return '请填写健身目标'

  const height = Number(form.height)
  const weight = Number(form.weight)
  const age = Number(form.age)
  const days = Number(form.week_train_days)

  if (!Number.isFinite(height) || height < 50 || height > 260) {
    return '身高需在 50-260cm 之间'
  }
  if (!Number.isFinite(weight) || weight < 20 || weight > 300) {
    return '体重需在 20-300kg 之间'
  }
  if (!Number.isInteger(age) || age < 10 || age > 120) {
    return '年龄需为 10-120 之间的整数'
  }
  if (!Number.isInteger(days) || days < 1 || days > 7) {
    return '每周训练天数需为 1-7 天'
  }
  if (!form.gender || !form.fit_level) {
    return '请选择性别与健身基础'
  }
  return ''
}

function submit() {
  const message = validate()
  if (message) {
    error.value = message
    return
  }
  error.value = ''

  emit('submit', {
    project_name: form.project_name.trim(),
    goal: form.goal.trim(),
    height: Number(form.height),
    weight: Number(form.weight),
    age: Number(form.age),
    gender: form.gender,
    fit_level: form.fit_level,
    injury: form.injury.trim(),
    equipment: form.equipment.trim(),
    week_train_days: Number(form.week_train_days),
    diet_taboo: form.diet_taboo.trim()
  })
}
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="open" class="overlay" @click.self="close">
        <div class="modal" role="dialog" aria-modal="true" :aria-label="editing ? '编辑健身项目' : '创建健身项目'">
          <div class="modal-head">
            <div>
              <p class="eyebrow">{{ editing ? 'EDIT PROJECT' : 'NEW PROJECT' }}</p>
              <h2>{{ editing ? '编辑健身项目' : '创建健身项目' }}</h2>
              <p class="modal-sub">档案越完整，AI 教练给出的方案越贴合。</p>
            </div>
            <button class="icon-btn" type="button" :disabled="loading" aria-label="关闭" @click="close">
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <path d="m3.5 3.5 9 9m0-9-9 9" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
              </svg>
            </button>
          </div>

          <form class="modal-form" @submit.prevent="submit">
            <div class="modal-body">
              <div class="form-grid">
                <label class="field span-2">
                  <span>项目名称</span>
                  <input
                    ref="nameInput"
                    v-model="form.project_name"
                    class="input"
                    type="text"
                    maxlength="100"
                    placeholder="例：三个月增肌计划"
                  />
                </label>

                <label class="field">
                  <span>健身目标</span>
                  <input
                    v-model="form.goal"
                    class="input"
                    type="text"
                    maxlength="100"
                    placeholder="例：增肌 / 减脂 / 提升力量"
                  />
                </label>

                <label class="field">
                  <span>性别</span>
                  <select v-model="form.gender" class="input select">
                    <option value="男">男</option>
                    <option value="女">女</option>
                    <option value="其他">其他</option>
                  </select>
                </label>

                <label class="field">
                  <span>身高（cm）</span>
                  <input
                    v-model.number="form.height"
                    class="input"
                    type="number"
                    min="50"
                    max="260"
                    step="0.1"
                    placeholder="175"
                  />
                </label>

                <label class="field">
                  <span>体重（kg）</span>
                  <input
                    v-model.number="form.weight"
                    class="input"
                    type="number"
                    min="20"
                    max="300"
                    step="0.1"
                    placeholder="70"
                  />
                </label>

                <label class="field">
                  <span>年龄</span>
                  <input
                    v-model.number="form.age"
                    class="input"
                    type="number"
                    min="10"
                    max="120"
                    step="1"
                    placeholder="28"
                  />
                </label>

                <label class="field">
                  <span>健身基础</span>
                  <select v-model="form.fit_level" class="input select">
                    <option value="新手">新手</option>
                    <option value="初级">初级</option>
                    <option value="中级">中级</option>
                    <option value="高级">高级</option>
                  </select>
                </label>

                <label class="field span-2">
                  <span>伤病情况</span>
                  <textarea
                    v-model="form.injury"
                    class="textarea"
                    maxlength="1000"
                    rows="2"
                    placeholder="例：右膝旧伤，深蹲时偶有不适；无其他伤病可填「无」"
                  />
                </label>

                <label class="field span-2">
                  <span>可用器械</span>
                  <textarea
                    v-model="form.equipment"
                    class="textarea"
                    maxlength="1000"
                    rows="2"
                    placeholder="例：哑铃、弹力带、可去健身房；居家无器械可填「无」"
                  />
                </label>

                <label class="field">
                  <span>每周可训练天数</span>
                  <select v-model.number="form.week_train_days" class="input select">
                    <option v-for="day in 7" :key="day" :value="day">{{ day }} 天</option>
                  </select>
                </label>

                <label class="field">
                  <span>饮食忌口 &amp; 过敏</span>
                  <input
                    v-model="form.diet_taboo"
                    class="input"
                    type="text"
                    maxlength="1000"
                    placeholder="例：乳糖不耐受、不吃牛肉"
                  />
                </label>
              </div>

              <p v-if="error" class="form-error">{{ error }}</p>
            </div>

            <div class="modal-foot">
              <button class="btn btn-ghost" type="button" :disabled="loading" @click="close">取消</button>
              <button class="btn btn-primary" type="submit" :disabled="loading">
                <span v-if="loading" class="spinner" />
                {{ loading ? '提交中…' : editing ? '保存修改' : '创建项目' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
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
  width: min(720px, 100%);
  max-height: calc(100vh - 48px);
  overflow: hidden;
  border-radius: 28px;
  background: #ffffff;
  box-shadow: 0 30px 80px rgba(8, 24, 16, 0.3);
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

.modal-form {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

.modal-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 24px 28px 26px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.span-2 {
  grid-column: span 2;
}

.modal-foot {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 18px 28px 22px;
  border-top: 1px solid var(--line);
  background: var(--surface-soft);
}

.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.22s ease;
}

.modal-enter-active .modal,
.modal-leave-active .modal {
  transition:
    transform 0.22s ease,
    opacity 0.22s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-from .modal,
.modal-leave-to .modal {
  opacity: 0;
  transform: translateY(14px) scale(0.985);
}

@media (max-width: 640px) {
  .overlay {
    align-items: flex-end;
    padding: 12px;
  }

  .modal {
    max-height: calc(100vh - 24px);
    border-radius: 24px;
  }

  .modal-head {
    padding: 22px 20px 0;
  }

  .modal-body {
    padding: 20px;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }

  .span-2 {
    grid-column: auto;
  }

  .modal-foot {
    padding: 16px 20px 20px;
  }
}
</style>
