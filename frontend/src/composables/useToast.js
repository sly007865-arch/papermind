import { ref } from 'vue'

const toasts = ref([])

let toastId = 0

export function useToast() {
  function showToast(message, type = 'info', duration = 3000) {
    const id = ++toastId
    const toast = { id, message, type, visible: true }
    toasts.value.push(toast)

    setTimeout(() => {
      toast.visible = false
      setTimeout(() => {
        const index = toasts.value.findIndex(t => t.id === id)
        if (index !== -1) {
          toasts.value.splice(index, 1)
        }
      }, 300)
    }, duration)
  }

  function success(message, duration = 3000) {
    showToast(message, 'success', duration)
  }

  function error(message, duration = 3000) {
    showToast(message, 'error', duration)
  }

  function info(message, duration = 3000) {
    showToast(message, 'info', duration)
  }

  return {
    toasts,
    showToast,
    success,
    error,
    info
  }
}
