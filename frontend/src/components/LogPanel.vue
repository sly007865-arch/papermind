<script setup>
import { ref, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { Terminal } from 'lucide-vue-next'

const props = defineProps({
  logs: {
    type: Array,
    default: () => []
  },
  isActive: {
    type: Boolean,
    default: false
  }
})

const logContainer = ref(null)
const autoScroll = ref(true)

function scrollToBottom() {
  if (logContainer.value && autoScroll.value) {
    nextTick(() => {
      logContainer.value.scrollTop = logContainer.value.scrollHeight
    })
  }
}

function handleScroll() {
  if (logContainer.value) {
    const { scrollTop, scrollHeight, clientHeight } = logContainer.value
    autoScroll.value = scrollHeight - scrollTop - clientHeight < 50
  }
}

watch(() => props.logs.length, () => {
  scrollToBottom()
})

watch(() => props.isActive, (active) => {
  if (active) {
    autoScroll.value = true
    scrollToBottom()
  }
})
</script>

<template>
  <div class="h-full flex flex-col bg-[#0f172a] rounded-lg overflow-hidden">
    <!-- Header -->
    <div class="px-4 py-3 bg-[#1e293b] border-b border-[#334155] flex items-center gap-2">
      <Terminal class="w-4 h-4 text-emerald-400" />
      <span class="text-sm font-medium text-emerald-300">终端日志</span>
    </div>

    <!-- Log content -->
    <div
      ref="logContainer"
      @scroll="handleScroll"
      class="flex-1 overflow-y-auto p-4 font-mono text-sm"
    >
      <div v-if="logs.length === 0" class="text-gray-500">
        等待上传论文...
      </div>

      <div
        v-for="(log, index) in logs"
        :key="index"
        :class="[
          'mb-1 leading-relaxed',
          log.type === 'error' ? 'text-red-400' :
          log.type === 'success' ? 'text-emerald-400' :
          log.type === 'info' ? 'text-blue-400' :
          'text-emerald-300'
        ]"
      >
        <span class="text-gray-500 mr-2">[{{ log.time }}]</span>
        <span v-html="log.message"></span>
      </div>

      <!-- Blinking cursor when active -->
      <div v-if="isActive" class="text-emerald-400 animate-pulse">
        ▋
      </div>
    </div>
  </div>
</template>

<style scoped>
.overflow-y-auto::-webkit-scrollbar {
  width: 4px;
}

.overflow-y-auto::-webkit-scrollbar-track {
  background: transparent;
}

.overflow-y-auto::-webkit-scrollbar-thumb {
  background: #475569;
  border-radius: 2px;
}
</style>
