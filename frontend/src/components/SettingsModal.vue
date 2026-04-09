<script setup>
import { ref, watch } from 'vue'
import { Settings, X, Eye, EyeOff } from 'lucide-vue-next'
import { getMinimaxKey, setMinimaxKey, getLlamaKey, setLlamaKey } from '../api.js'

const props = defineProps({
  show: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'saved'])

const minimaxKey = ref(getMinimaxKey())
const llamaKey = ref(getLlamaKey())
const showMinimaxSecret = ref(false)
const showLlamaSecret = ref(false)

function handleSave() {
  setMinimaxKey(minimaxKey.value.trim())
  setLlamaKey(llamaKey.value.trim())
  emit('saved')
  emit('close')
}

function handleClose() {
  emit('close')
}

function toggleMinimaxSecret() {
  showMinimaxSecret.value = !showMinimaxSecret.value
}

function toggleLlamaSecret() {
  showLlamaSecret.value = !showLlamaSecret.value
}

watch(() => props.show, (newVal) => {
  if (newVal) {
    minimaxKey.value = getMinimaxKey()
    llamaKey.value = getLlamaKey()
  }
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="show"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
      @click.self="handleClose"
    >
      <div class="bg-white rounded-xl shadow-2xl w-full max-w-md mx-4 overflow-hidden">
        <!-- Header -->
        <div class="flex items-center justify-between px-6 py-4 border-b border-gray-100">
          <div class="flex items-center gap-2">
            <Settings class="w-5 h-5 text-indigo-500" />
            <h2 class="text-lg font-semibold text-gray-800">设置</h2>
          </div>
          <button
            @click="handleClose"
            class="p-1 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X class="w-5 h-5 text-gray-500" />
          </button>
        </div>

        <!-- Body -->
        <div class="px-6 py-5 space-y-5">
          <!-- Minimax Key -->
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-2">
              Minimax API Key
            </label>
            <div class="relative">
              <input
                v-model="minimaxKey"
                :type="showMinimaxSecret ? 'text' : 'password'"
                placeholder="请输入 Minimax API Key"
                class="w-full px-4 py-2.5 pr-10 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
              />
              <button
                type="button"
                @click="toggleMinimaxSecret"
                class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                <EyeOff v-if="showMinimaxSecret" class="w-4 h-4" />
                <Eye v-else class="w-4 h-4" />
              </button>
            </div>
            <p class="mt-1.5 text-xs text-gray-400">用于文献分析和 AI 问答功能</p>
          </div>

          <!-- LlamaParse Key -->
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-2">
              LlamaParse API Key
            </label>
            <div class="relative">
              <input
                v-model="llamaKey"
                :type="showLlamaSecret ? 'text' : 'password'"
                placeholder="请输入 LlamaParse API Key"
                class="w-full px-4 py-2.5 pr-10 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
              />
              <button
                type="button"
                @click="toggleLlamaSecret"
                class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                <EyeOff v-if="showLlamaSecret" class="w-4 h-4" />
                <Eye v-else class="w-4 h-4" />
              </button>
            </div>
            <p class="mt-1.5 text-xs text-gray-400">用于解析 PDF 文档内容</p>
          </div>
        </div>

        <!-- Footer -->
        <div class="flex justify-end gap-3 px-6 py-4 bg-gray-50 border-t border-gray-100">
          <button
            @click="handleClose"
            class="px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
          >
            取消
          </button>
          <button
            @click="handleSave"
            class="px-4 py-2 text-sm font-medium text-white bg-indigo-500 hover:bg-indigo-600 rounded-lg transition-colors"
          >
            保存
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
