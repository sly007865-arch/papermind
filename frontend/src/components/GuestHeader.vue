<script setup>
import { ref, onMounted } from 'vue'
import { Settings, User, RefreshCw } from 'lucide-vue-next'
import { withNgrokHeaders } from '../api.js'

const props = defineProps({
  tokenInfo: {
    type: Object,
    default: () => ({ name: '租客', remaining: 0 })
  }
})

const emit = defineEmits(['logout', 'refresh'])

const loading = ref(false)

async function handleRefresh() {
  loading.value = true
  try {
    const response = await fetch('/api/guest/status', {
      headers: withNgrokHeaders({
        'X-Guest-Token': localStorage.getItem('papermind-guest-token') || ''
      })
    })
    if (response.ok) {
      const data = await response.json()
      emit('refresh', data)
    }
  } catch (e) {
    console.error('Failed to refresh status:', e)
  } finally {
    loading.value = false
  }
}

function handleLogout() {
  localStorage.removeItem('papermind-guest-token')
  localStorage.removeItem('papermind-guest-token-info')
  emit('logout')
}
</script>

<template>
  <header class="h-[52px] bg-white border-b border-gray-100 flex items-center justify-between px-4 flex-shrink-0">
    <div class="flex items-center gap-2">
      <User class="w-5 h-5 text-purple-500" />
      <span class="font-semibold text-gray-800">PaperMind</span>
      <span class="text-xs text-gray-400 ml-2">租客模式</span>
    </div>

    <div class="flex items-center gap-3">
      <!-- 剩余额度显示 -->
      <div class="flex items-center gap-2 px-3 py-1.5 bg-purple-50 rounded-lg">
        <span class="text-sm text-purple-600">剩余额度：</span>
        <span class="text-lg font-bold text-purple-600">{{ tokenInfo.remaining }}</span>
        <span class="text-sm text-purple-500">篇</span>
      </div>

      <!-- 刷新按钮 -->
      <button
        @click="handleRefresh"
        class="p-2 hover:bg-gray-100 rounded-lg transition-colors"
        :class="{ 'animate-spin': loading }"
        title="刷新状态"
      >
        <RefreshCw class="w-5 h-5 text-gray-500" />
      </button>

      <!-- 退出登录 -->
      <button
        @click="handleLogout"
        class="px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
      >
        退出
      </button>
    </div>
  </header>
</template>
