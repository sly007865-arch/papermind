<script setup>
import { ref, nextTick, onMounted, watch } from 'vue'
import { Send, MessageCircle, Bot, User } from 'lucide-vue-next'
import { renderMarkdown } from '../composables/useMarkdown.js'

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

function renderMessage(content) {
  if (!content) return ''
  return renderMarkdown(content)
}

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

watch(() => props.chatHistory.length, () => {
  scrollToBottom()
})

onMounted(() => {
  scrollToBottom()
})
</script>

<template>
  <div class="h-full flex flex-col bg-white rounded-xl chat-panel">
    <!-- Header -->
    <div class="chat-header">
      <div class="header-icon">
        <MessageCircle class="w-5 h-5" />
      </div>
      <div class="header-text">
        <span class="header-title">AI 问答</span>
        <span class="header-subtitle">基于论文内容智能回答</span>
      </div>
    </div>

    <!-- Chat messages -->
    <div ref="chatContainer" class="chat-messages">
      <div v-if="chatHistory.length === 0" class="empty-state">
        <div class="empty-icon">
          <Bot class="w-14 h-14" />
        </div>
        <p class="empty-text">开始与论文对话</p>
        <p class="empty-hint">基于当前论文内容提问</p>
      </div>

      <div
        v-for="(msg, index) in chatHistory"
        :key="index"
        :class="['message-wrapper', msg.role === 'user' ? 'user-message' : 'assistant-message']"
      >
        <!-- Avatar -->
        <div :class="['message-avatar', msg.role === 'user' ? 'user-avatar' : 'assistant-avatar']">
          <User v-if="msg.role === 'user'" class="w-4 h-4" />
          <Bot v-else class="w-4 h-4" />
        </div>

        <!-- Message bubble -->
        <div :class="['message-bubble', msg.role === 'user' ? 'user-bubble' : 'assistant-bubble']">
          <div v-if="msg.role === 'assistant'" class="bubble-markdown" v-html="renderMessage(msg.content)"></div>
          <p v-else class="whitespace-pre-wrap">{{ msg.content }}</p>
        </div>
      </div>

      <!-- Streaming indicator -->
      <div v-if="isStreaming" class="message-wrapper assistant-message">
        <div class="message-avatar assistant-avatar">
          <Bot class="w-4 h-4" />
        </div>
        <div class="message-bubble assistant-bubble">
          <div class="streaming-indicator">
            <span class="dot"></span>
            <span class="dot"></span>
            <span class="dot"></span>
          </div>
        </div>
      </div>
    </div>

    <!-- Input area -->
    <div class="chat-input-area">
      <div class="input-wrapper">
        <textarea
          v-model="inputText"
          @keydown="handleKeydown"
          :disabled="disabled"
          placeholder="输入问题，按 Enter 发送..."
          rows="1"
          class="chat-input"
        ></textarea>
        <button
          @click="handleSend"
          :disabled="disabled || !inputText.trim() || isStreaming"
          :class="['send-button', disabled || !inputText.trim() || isStreaming ? 'send-button-disabled' : 'send-button-active']"
        >
          <Send class="w-4 h-4" />
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat-panel {
  border: 1px solid rgba(30, 58, 95, 0.08);
  box-shadow: 0 4px 16px rgba(30, 58, 95, 0.06);
  overflow: hidden;
}

.chat-header {
  padding: 1rem 1.25rem;
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
  color: white;
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.header-icon {
  width: 40px;
  height: 40px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.header-title {
  font-weight: 600;
  font-size: 1rem;
  display: block;
}

.header-subtitle {
  font-size: 0.75em;
  opacity: 0.8;
  display: block;
  margin-top: 2px;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  background: #fafbfc;
}

.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: var(--text-muted);
  padding: 2rem;
}

.empty-icon {
  width: 80px;
  height: 80px;
  background: linear-gradient(135deg, var(--primary-lighter) 0%, #e8eef5 100%);
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 1rem;
  color: var(--primary);
  opacity: 0.6;
}

.empty-text {
  font-size: 1rem;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 0.25rem;
}

.empty-hint {
  font-size: 0.85em;
  color: var(--text-muted);
}

.message-wrapper {
  display: flex;
  gap: 0.75rem;
  animation: message-enter 0.3s ease;
}

@keyframes message-enter {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.user-message {
  flex-direction: row-reverse;
}

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.user-avatar {
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
  color: white;
}

.assistant-avatar {
  background: #e8eef5;
  color: var(--primary);
}

.message-bubble {
  max-width: 85%;
  padding: 0.85rem 1.1rem;
  border-radius: 16px;
  font-size: 0.95em;
  line-height: 1.6;
}

.user-bubble {
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
  color: white;
  border-bottom-right-radius: 4px;
}

.assistant-bubble {
  background: white;
  color: var(--text-primary);
  border-bottom-left-radius: 4px;
  box-shadow: 0 1px 3px rgba(30, 58, 95, 0.08);
}

.bubble-markdown {
  font-size: 0.95em;
  line-height: 1.7;
}

.bubble-markdown :deep(p) {
  margin: 0 0 0.5em 0;
}

.bubble-markdown :deep(p:last-child) {
  margin-bottom: 0;
}

.bubble-markdown :deep(strong) {
  font-weight: 600;
}

.bubble-markdown :deep(code) {
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  font-size: 0.85em;
  background: rgba(30, 58, 95, 0.08);
  padding: 0.15em 0.35em;
  border-radius: 4px;
}

.streaming-indicator {
  display: flex;
  gap: 4px;
  padding: 0.25rem 0;
}

.streaming-indicator .dot {
  width: 8px;
  height: 8px;
  background: var(--primary);
  border-radius: 50%;
  animation: bounce 1.4s ease-in-out infinite;
}

.streaming-indicator .dot:nth-child(2) {
  animation-delay: 0.2s;
}

.streaming-indicator .dot:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes bounce {
  0%, 60%, 100% { transform: translateY(0); }
  30% { transform: translateY(-6px); }
}

.chat-input-area {
  padding: 1rem 1.25rem;
  background: white;
  border-top: 1px solid rgba(30, 58, 95, 0.08);
}

.input-wrapper {
  display: flex;
  gap: 0.75rem;
  align-items: flex-end;
}

.chat-input {
  flex: 1;
  padding: 0.85rem 1.1rem;
  border: 1.5px solid #e2e8f0;
  border-radius: 12px;
  font-size: 0.95em;
  line-height: 1.5;
  resize: none;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
  font-family: inherit;
  background: #fafbfc;
}

.chat-input:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(30, 58, 95, 0.1);
  background: white;
}

.chat-input:disabled {
  background: #f5f7fa;
  color: var(--text-muted);
  cursor: not-allowed;
}

.chat-input::placeholder {
  color: var(--text-muted);
}

.send-button {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s ease;
  flex-shrink: 0;
}

.send-button-active {
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
  color: white;
  box-shadow: 0 2px 8px rgba(30, 58, 95, 0.25);
}

.send-button-active:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(30, 58, 95, 0.3);
}

.send-button-disabled {
  background: #e8eef5;
  color: #a0aec0;
  cursor: not-allowed;
}
</style>
