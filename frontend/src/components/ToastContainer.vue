<script setup>
import { CheckCircle, XCircle, Info, X } from 'lucide-vue-next'

defineProps({
  toasts: {
    type: Array,
    default: () => []
  }
})

function getIcon(type) {
  switch (type) {
    case 'success': return CheckCircle
    case 'error': return XCircle
    default: return Info
  }
}

function getClasses(type) {
  switch (type) {
    case 'success': return 'bg-green-50 text-green-700 border-green-200'
    case 'error': return 'bg-red-50 text-red-700 border-red-200'
    default: return 'bg-blue-50 text-blue-700 border-blue-200'
  }
}
</script>

<template>
  <Teleport to="body">
    <div class="fixed top-4 left-1/2 -translate-x-1/2 z-[100] flex flex-col gap-2">
      <TransitionGroup name="toast">
        <div
          v-for="toast in toasts"
          :key="toast.id"
          :class="[
            'flex items-center gap-3 px-4 py-3 rounded-lg border shadow-lg min-w-[280px]',
            getClasses(toast.type),
            toast.visible ? 'toast-enter' : 'toast-exit'
          ]"
        >
          <component :is="getIcon(toast.type)" class="w-5 h-5 flex-shrink-0" />
          <span class="flex-1 text-sm font-medium">{{ toast.message }}</span>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.toast-enter-active {
  animation: toast-in 0.3s ease-out forwards;
}

.toast-leave-active {
  animation: toast-out 0.3s ease-in forwards;
}

@keyframes toast-in {
  from {
    transform: translateY(-100%);
    opacity: 0;
  }
  to {
    transform: translateY(0);
    opacity: 1;
  }
}

@keyframes toast-out {
  from {
    transform: translateY(0);
    opacity: 1;
  }
  to {
    transform: translateY(-100%);
    opacity: 0;
  }
}
</style>
