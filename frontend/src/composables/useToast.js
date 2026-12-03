import { reactive } from 'vue'

const state = reactive({ items: [] })
let seed = 0

function remove(id) {
  const index = state.items.findIndex((item) => item.id === id)
  if (index !== -1) {
    state.items.splice(index, 1)
  }
}

function push(type, message) {
  const id = ++seed
  state.items.push({ id, type, message })
  if (state.items.length > 4) {
    state.items.shift()
  }
  window.setTimeout(() => remove(id), 3600)
}

export function useToast() {
  return {
    state,
    remove,
    success: (message) => push('success', message),
    error: (message) => push('error', message)
  }
}
