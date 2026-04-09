<script setup>
import { ref, computed, onMounted } from 'vue'
import { Settings, FileText } from 'lucide-vue-next'
import { getMinimaxKey, getLlamaKey, uploadPDF, streamAnalyze, saveHistoryRecord, db } from './api.js'
import { useToast } from './composables/useToast.js'
import ToastContainer from './components/ToastContainer.vue'
import HistoryPanel from './components/HistoryPanel.vue'
import ContentArea from './components/ContentArea.vue'
import LogPanel from './components/LogPanel.vue'
import ChatPanel from './components/ChatPanel.vue'
import SettingsModal from './components/SettingsModal.vue'

const { toasts, success, error, info } = useToast()

// UI State
const showSettings = ref(false)
const rightPanelMode = ref('idle') // 'idle' | 'log' | 'chat'

// History
const historyRef = ref(null)
const currentRecordId = ref(null)

// Content
const paperTitle = ref('')
const paperType = ref(null)
const analysisResult = ref(null)
const isAnalyzing = ref(false)
const streamingModule = ref(null)

// Logs
const logs = ref([])
let logTimer = null

// Chat
const chatHistory = ref([])
const currentFileId = ref(null)

// Computed
const hasKeys = computed(() => {
  return !!getMinimaxKey() && !!getLlamaKey()
})

// Methods
function formatTime(date) {
  return date.toLocaleTimeString('zh-CN', { hour12: false })
}

function addLog(message, type = 'info') {
  const time = formatTime(new Date())
  logs.value.push({ time, message, type })
}

function clearLogs() {
  logs.value = []
}

function openSettings() {
  showSettings.value = true
}

function handleSettingsSaved() {
  success('设置已保存')
}

async function handleFileSelected(file) {
  if (!hasKeys.value) {
    error('请先在设置中配置 API Key')
    openSettings()
    return
  }

  isAnalyzing.value = true
  paperTitle.value = file.name.replace('.pdf', '')
  paperType.value = null
  analysisResult.value = null
  streamingModule.value = null
  chatHistory.value = []
  clearLogs()
  rightPanelMode.value = 'log'

  addLog(`📄 文件接收成功：${file.name}`, 'info')
  addLog('🔍 正在上传并解析文档...', 'info')

  try {
    const llamaKey = getLlamaKey()
    const uploadResult = await uploadPDF(file, llamaKey)
    currentFileId.value = uploadResult.file_id

    addLog('✅ 文档解析完成', 'success')
    addLog('🤖 正在判断文献类型...', 'info')

    // Start SSE analysis
    const minimaxKey = getMinimaxKey()

    streamAnalyze(
      currentFileId.value,
      minimaxKey,
      // onLog
      (logMsg) => {
        addLog(logMsg, 'info')
      },
      // onContent
      (data) => {
        if (data.type === 'type') {
          paperType.value = data.content
          addLog(`✅ 文献类型：${data.content === 'research' ? '研究型' : '综述型'}`, 'success')
        } else if (data.type === 'module') {
          streamingModule.value = data.content
          if (!analysisResult.value) {
            analysisResult.value = {}
          }
          analysisResult.value[data.content] = ''
          addLog(`📝 开始提取：${data.content}...`, 'info')
        } else if (data.type === 'content') {
          if (!analysisResult.value) {
            analysisResult.value = {}
          }
          if (!analysisResult.value[data.module]) {
            analysisResult.value[data.module] = ''
          }
          analysisResult.value[data.module] += data.content
        } else if (data.type === 'done') {
          streamingModule.value = null
          addLog('🎉 分析完成！', 'success')
        }
      },
      // onDone
      async () => {
        isAnalyzing.value = false

        // Save to history
        if (paperTitle.value && paperType.value && analysisResult.value) {
          try {
            await saveHistoryRecord({
              title: paperTitle.value,
              filename: file.name,
              type: paperType.value,
              result: analysisResult.value,
              chatHistory: []
            })
            historyRef.value?.loadHistory()
          } catch (e) {
            console.error('Failed to save history:', e)
          }
        }

        // Switch to chat after 3 seconds
        setTimeout(() => {
          rightPanelMode.value = 'chat'
          success('分析完成，可以开始提问了')
        }, 3000)
      },
      // onError
      (errMsg) => {
        isAnalyzing.value = false
        addLog(`❌ 错误：${errMsg}`, 'error')
        error('分析失败：' + errMsg)
      }
    )
  } catch (e) {
    isAnalyzing.value = false
    addLog(`❌ 错误：${e.message}`, 'error')
    error(e.message)
  }
}

async function handleSelectRecord(record) {
  currentRecordId.value = record.id
  paperTitle.value = record.title
  paperType.value = record.type
  analysisResult.value = record.result
  chatHistory.value = record.chatHistory || []
  currentFileId.value = record.filename

  isAnalyzing.value = false
  streamingModule.value = null
  rightPanelMode.value = 'chat'
}

function handleNewUpload() {
  currentRecordId.value = null
  paperTitle.value = ''
  paperType.value = null
  analysisResult.value = null
  chatHistory.value = []
  currentFileId.value = null
  streamingModule.value = null
  rightPanelMode.value = 'idle'
}

async function handleSendMessage(text, setStreaming) {
  const minimaxKey = getMinimaxKey()
  if (!minimaxKey) {
    error('请先配置 Minimax API Key')
    return
  }

  // Add user message
  chatHistory.value.push({
    role: 'user',
    content: text
  })

  // Add placeholder for assistant
  chatHistory.value.push({
    role: 'assistant',
    content: ''
  })

  setStreaming(true)

  try {
    const formData = new FormData()
    formData.append('file_id', currentFileId.value)
    formData.append('question', text)
    formData.append('chat_history', JSON.stringify(chatHistory.value.slice(1, -1)))
    formData.append('minimax_key', minimaxKey)

    const response = await fetch('/api/chat', {
      method: 'POST',
      body: formData
    })

    if (!response.ok) {
      throw new Error('问答请求失败')
    }

    // Handle SSE response
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let assistantMessage = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      const chunk = decoder.decode(value)

      // Parse SSE data: data: xxx\n\n
      const lines = chunk.split('\n')
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6).trim()
          if (data) {
            assistantMessage += data
            // Update the last message
            const lastMsg = chatHistory.value[chatHistory.value.length - 1]
            if (lastMsg && lastMsg.role === 'assistant') {
              lastMsg.content = assistantMessage
            }
          }
        }
      }
    }

    setStreaming(false)
  } catch (e) {
    setStreaming(false)
    error(e.message)
    // Remove failed messages
    chatHistory.value.pop()
    chatHistory.value.pop()
  }
}

async function handleExportPDF() {
  const { default: jsPDF } = await import('jspdf')
  const { default: html2canvas } = await import('html2canvas')

  try {
    const contentEl = document.getElementById('content-area')
    if (!contentEl) {
      error('导出失败：找不到内容区域')
      return
    }

    const canvas = await html2canvas(contentEl, {
      scale: 2,
      useCORS: true,
      backgroundColor: '#f9fafb'
    })

    const imgData = canvas.toDataURL('image/png')
    const pdf = new jsPDF('p', 'mm', 'a4')
    const pdfWidth = pdf.internal.pageSize.getWidth()
    const pdfHeight = (canvas.height * pdfWidth) / canvas.width

    pdf.addImage(imgData, 'PNG', 0, 0, pdfWidth, pdfHeight)
    pdf.save(`${paperTitle.value}_分析报告.pdf`)

    success('PDF 导出成功')
  } catch (e) {
    error('导出失败：' + e.message)
  }
}
</script>

<template>
  <div class="h-screen flex flex-col bg-gray-50">
    <!-- Top Navbar -->
    <header class="h-[52px] bg-white border-b border-gray-100 flex items-center justify-between px-4 flex-shrink-0">
      <div class="flex items-center gap-2">
        <FileText class="w-5 h-5 text-indigo-500" />
        <span class="font-semibold text-gray-800">PaperMind</span>
      </div>
      <button
        @click="openSettings"
        class="p-2 hover:bg-gray-100 rounded-lg transition-colors"
        title="设置"
      >
        <Settings class="w-5 h-5 text-gray-500" />
      </button>
    </header>

    <!-- Main Content -->
    <div class="flex-1 flex overflow-hidden">
      <!-- Left: History Panel -->
      <HistoryPanel
        ref="historyRef"
        :current-record-id="currentRecordId"
        @select-record="handleSelectRecord"
        @new-upload="handleNewUpload"
      />

      <!-- Center: Content Area -->
      <div id="content-area" class="flex-1 overflow-hidden">
        <ContentArea
          :current-record="currentRecordId"
          :analysis-result="analysisResult"
          :is-analyzing="isAnalyzing"
          :paper-title="paperTitle"
          :paper-type="paperType"
          :streaming-module="streamingModule"
          @file-selected="handleFileSelected"
          @export-pdf="handleExportPDF"
          @new-upload="handleNewUpload"
          @error="error"
        />
      </div>

      <!-- Right: Log Panel / Chat Panel -->
      <div class="w-[320px] flex-shrink-0 p-4 bg-gray-50">
        <LogPanel
          v-if="rightPanelMode === 'log' || rightPanelMode === 'idle'"
          :logs="logs"
          :is-active="isAnalyzing"
          class="h-full"
        />
        <ChatPanel
          v-else-if="rightPanelMode === 'chat'"
          :chat-history="chatHistory"
          :disabled="!currentFileId"
          @send-message="handleSendMessage"
          class="h-full"
        />
      </div>
    </div>

    <!-- Settings Modal -->
    <SettingsModal
      :show="showSettings"
      @close="showSettings = false"
      @saved="handleSettingsSaved"
    />

    <!-- Toast Container -->
    <ToastContainer :toasts="toasts" />
  </div>
</template>
