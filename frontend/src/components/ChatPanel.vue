<script setup>
import { ref, nextTick, onMounted } from 'vue'
import { Send, MessageCircle, Bot, User } from 'lucide-vue-next'

const props = defineProps({
  chatHistory: {
    type: Array,
    default: () => []
  },
  disabled: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['send-message'])

const inputText = ref('')
const chatContainer = ref(null)
const isStreaming = ref(false)

function scrollToBottom() {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight
    }
  })
}

async function handleSend() {
  const text = inputText.value.trim()
  if (!text || props.disabled || isStreaming.value) return

  emit('send-message', text, (streaming) => {
    isStreaming.value = streaming
  })
  inputText.value = ''
  scrollToBottom()
}

function handleKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

onMounted(() => {
  scrollToBottom()
})
</script>

<template>
  <div class="h-full flex flex-col bg-white rounded-lg overflow-hidden">
    <!-- Header -->
    <div class="px-4 py-3 bg-indigo-500 text-white flex items-center gap-2">
      <MessageCircle class="w-4 h-4" />
      <span class="text-sm font-medium">AI 问答</span>
    </div>

    <!-- Chat messages -->
    <div
      ref="chatContainer"
      class="flex-1 overflow-y-auto p-4 space-y-4"
    >
      <div v-if="chatHistory.length === 0" class="h-full flex flex-col items-center justify-center text-gray-400">
        <Bot class="w-12 h-12 mb-3 opacity-50" />
        <p class="text-sm">基于当前论文内容提问</p>
      </div>

      <div
        v-for="(msg, index) in chatHistory"
        :key="index"
        :class="[
          'flex gap-3',
          msg.role === 'user' ? 'flex-row-reverse' : ''
        ]"
      >
        <!-- Avatar -->
        <div
          :class="[
            'w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0',
            msg.role === 'user' ? 'bg-indigo-100' : 'bg-gray-100'
          ]"
        >
          <User v-if="msg.role === 'user'" class="w-4 h-4 text-indigo-500" />
          <Bot v-else class="w-4 h-4 text-gray-500" />
        </div>

        <!-- Message bubble -->
        <div
          :class="[
            'max-w-[80%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed',
            msg.role === 'user'
              ? 'bg-indigo-500 text-white rounded-tr-sm'
              : 'bg-gray-100 text-gray-700 rounded-tl-sm'
          ]"
        >
          <p class="whitespace-pre-wrap">{{ msg.content }}</p>
        </div>
      </div>

      <!-- Streaming indicator -->
      <div v-if="isStreaming" class="flex gap-3">
        <div class="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center">
          <Bot class="w-4 h-4 text-gray-500" />
        </div>
        <div class="bg-gray-100 px-4 py-2.5 rounded-2xl rounded-tl-sm">
          <div class="flex gap-1">
            <span class="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style="animation-delay: 0ms"></span>
            <span class="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style="animation-delay: 150ms"></span>
            <span class="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style="animation-delay: 300ms"></span>
          </div>
        </div>
      </div>
    </div>

    <!-- Input area -->
    <div class="p-3 border-t border-gray-100">
      <div class="flex gap-2">
        <textarea
          v-model="inputText"
          @keydown="handleKeydown"
          :disabled="disabled"
          placeholder="输入问题，按 Enter 发送..."
          rows="1"
          class="flex-1 px-4 py-2.5 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent resize-none text-sm"
        ></textarea>
        <button
          @click="handleSend"
          :disabled="disabled || !inputText.trim() || isStreaming"
          :class="[
            'px-4 py-2.5 rounded-xl transition-colors flex items-center justify-center',
            disabled || !inputText.trim() || isStreaming
              ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
              : 'bg-indigo-500 hover:bg-indigo-600 text-white'
          ]"
        >
          <Send class="w-4 h-4" />
        </button>
      </div>
    </div>
  </div>
</template>
