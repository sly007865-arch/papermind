<script setup>
import { ref, computed, onMounted, toRaw } from 'vue'
import { Settings, FileText } from 'lucide-vue-next'
import { apiUrl, getMinimaxKey, getLlamaKey, uploadPDF, guestUpload, streamAnalyze, guestStreamAnalyze, saveHistoryRecord, updateHistoryRecord, getParsedText, translateTitle, getGuestToken, getGuestTokenInfo, checkAdminStatus, withNgrokHeaders } from './api.js'
import { useToast } from './composables/useToast.js'
import ToastContainer from './components/ToastContainer.vue'
import HistoryPanel from './components/HistoryPanel.vue'
import ContentArea from './components/ContentArea.vue'
import LogPanel from './components/LogPanel.vue'
import ChatPanel from './components/ChatPanel.vue'
import SettingsModal from './components/SettingsModal.vue'
import LoginPage from './components/LoginPage.vue'
import GuestHeader from './components/GuestHeader.vue'
import AdminDashboard from './components/AdminDashboard.vue'

const { toasts, success, error, info } = useToast()

// App Mode: 'login' | 'admin' | 'guest'
const appMode = ref('login')

// Admin State
const adminPassword = ref('')
const showAdminDashboard = ref(false)

// Guest State
const guestTokenInfo = ref({ name: '租客', remaining: 0 })

// UI State
const showSettings = ref(false)
const rightPanelMode = ref('idle') // 'idle' | 'log' | 'chat'

// History
const historyRef = ref(null)
const currentRecordId = ref(null)

// Content
const paperTitle = ref('')
const paperTitleZh = ref('')
const paperType = ref(null)
const analysisResult = ref(null)
const isAnalyzing = ref(false)
const isTranslatingTitle = ref(false)
const streamingModule = ref(null)
let titleTranslationRequestId = 0

// Logs
const logs = ref([])

// Chat
const chatHistory = ref([])
const currentFileId = ref(null)
const loadedParsedText = ref('')

// Panel Resize State
const leftPanelWidth = ref(parseInt(localStorage.getItem('papermind-left-width')) || 220)
const rightPanelWidth = ref(parseInt(localStorage.getItem('papermind-right-width')) || 480)
const isResizing = ref(false)
const activeHandle = ref(null)

// Panel Resize Methods
function startResize(handle) {
  isResizing.value = true
  activeHandle.value = handle
  document.addEventListener('mousemove', handleMouseMove)
  document.addEventListener('mouseup', stopResize)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
}

function handleMouseMove(e) {
  if (!isResizing.value) return

  if (activeHandle.value === 'left') {
    const newWidth = Math.max(160, Math.min(400, e.clientX))
    leftPanelWidth.value = newWidth
  } else if (activeHandle.value === 'right') {
    const newWidth = Math.max(300, Math.min(700, window.innerWidth - e.clientX))
    rightPanelWidth.value = newWidth
  }
}

function stopResize() {
  isResizing.value = false
  activeHandle.value = null
  document.removeEventListener('mousemove', handleMouseMove)
  document.removeEventListener('mouseup', stopResize)
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
  localStorage.setItem('papermind-left-width', leftPanelWidth.value)
  localStorage.setItem('papermind-right-width', rightPanelWidth.value)
}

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

function shouldTranslateTitle(title) {
  return /[A-Za-z]/.test(title || '')
}

function normalizeTranslatedTitle(originalTitle, translatedTitle) {
  const translated = String(translatedTitle || '').trim()
  if (!translated) return ''
  if (translated.toLowerCase() === String(originalTitle || '').trim().toLowerCase()) return ''
  return translated
}

async function translateCurrentTitle(options = {}) {
  const { recordId = null } = options
  const title = paperTitle.value.trim()
  const requestId = ++titleTranslationRequestId

  paperTitleZh.value = ''
  isTranslatingTitle.value = false

  if (!title || !shouldTranslateTitle(title)) {
    return ''
  }

  const minimaxKey = appMode.value === 'guest' ? 'unused' : getMinimaxKey()
  const guestToken = appMode.value === 'guest' ? getGuestToken() : ''

  if (appMode.value === 'admin' && !minimaxKey) {
    return ''
  }

  isTranslatingTitle.value = true

  try {
    const translated = normalizeTranslatedTitle(
      title,
      await translateTitle(title, minimaxKey, guestToken)
    )

    if (requestId === titleTranslationRequestId && paperTitle.value.trim() === title) {
      paperTitleZh.value = translated
    }

    if (recordId && translated) {
      await updateHistoryRecord(recordId, { translatedTitle: translated })
      historyRef.value?.loadHistory()
    }

    return translated
  } catch (e) {
    console.error('Failed to translate title:', e)
    return ''
  } finally {
    if (requestId === titleTranslationRequestId) {
      isTranslatingTitle.value = false
    }
  }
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

// Login handlers
function handleAdminLogin(data) {
  adminPassword.value = data.password
  appMode.value = 'admin'
}

function handleGuestLogin(data) {
  guestTokenInfo.value = { name: data.name, remaining: data.remaining }
  appMode.value = 'guest'
}

function handleLogout() {
  localStorage.removeItem('papermind-guest-token')
  localStorage.removeItem('papermind-guest-token-info')
  localStorage.removeItem('papermind-admin-password')
  adminPassword.value = ''
  appMode.value = 'login'
}

function handleGuestRefresh(data) {
  guestTokenInfo.value = { name: data.name, remaining: data.remaining }
}

// File upload handler - different for admin and guest
async function handleFileSelected(file) {
  isAnalyzing.value = true
  paperTitle.value = file.name.replace(/\.pdf$/i, '')
  paperTitleZh.value = ''
  isTranslatingTitle.value = false
  paperType.value = null
  analysisResult.value = null
  streamingModule.value = null
  chatHistory.value = []
  clearLogs()
  rightPanelMode.value = 'log'
  let titleTranslationPromise = Promise.resolve('')

  addLog(`📄 文件接收成功：${file.name}`, 'info')
  addLog('🔍 正在上传并解析文档...', 'info')

  try {
    let uploadResult

    if (appMode.value === 'guest') {
      // Guest mode - use guest upload API
      uploadResult = await guestUpload(file)

      // 更新剩余额度
      if (uploadResult.remaining !== undefined) {
        guestTokenInfo.value.remaining = uploadResult.remaining
      }

      addLog('✅ 文档解析完成', 'success')
      addLog(`📊 剩余额度：${uploadResult.remaining}`, 'info')
    } else {
      // Admin mode - use regular upload
      const llamaKey = getLlamaKey()
      if (!llamaKey) {
        error('请先在设置中配置 API Key')
        return
      }
      uploadResult = await uploadPDF(file, llamaKey)
      addLog('✅ 文档解析完成', 'success')
    }

    currentFileId.value = uploadResult.file_id
    titleTranslationPromise = translateCurrentTitle()
    addLog('🤖 正在判断文献类型...', 'info')

    // Start SSE analysis
    const startAnalysisStream = appMode.value === 'guest'
      ? (fileId, onLog, onContent, onDone, onError) => guestStreamAnalyze(fileId, onLog, onContent, onDone, onError)
      : (fileId, onLog, onContent, onDone, onError) => streamAnalyze(fileId, getMinimaxKey(), onLog, onContent, onDone, onError)

    startAnalysisStream(
      currentFileId.value,
      (logMsg) => { addLog(logMsg, 'info') },
      (data) => {
        if (data.type === 'type') {
          paperType.value = data.content
          addLog(`✅ 文献类型：${data.content === 'research' ? '研究型' : '综述型'}`, 'success')
        } else if (data.type === 'module') {
          streamingModule.value = data.content
          if (!analysisResult.value) analysisResult.value = {}
          analysisResult.value[data.content] = ''
          addLog(`📝 开始提取：${data.content}...`, 'info')
        } else if (data.type === 'content') {
          if (!analysisResult.value) analysisResult.value = {}
          if (!analysisResult.value[data.module]) analysisResult.value[data.module] = ''
          analysisResult.value[data.module] += data.content
        } else if (data.type === 'done') {
          streamingModule.value = null
          addLog('🎉 分析完成！', 'success')
        }
      },
      async () => {
        isAnalyzing.value = false

        if (paperTitle.value && paperType.value && analysisResult.value) {
          try {
            let parsedText = ''
            try {
              parsedText = await getParsedText(currentFileId.value)
            } catch (e) {
              console.error('Failed to get parsed text:', e)
            }

            const record = {
              title: paperTitle.value,
              translatedTitle: paperTitleZh.value || await titleTranslationPromise,
              filename: file.name,
              fileId: currentFileId.value,
              type: paperType.value,
              result: JSON.parse(JSON.stringify(toRaw(analysisResult.value))),
              chatHistory: [],
              parsedText
            }
            await saveHistoryRecord(record)
            historyRef.value?.loadHistory()
          } catch (e) {
            console.error('Failed to save history:', e)
          }
        }

        setTimeout(() => {
          rightPanelMode.value = 'chat'
          success('分析完成，可以开始提问了')
        }, 3000)
      },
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
  paperTitleZh.value = record.translatedTitle || ''
  paperType.value = record.type
  analysisResult.value = record.result
  chatHistory.value = record.chatHistory || []
  currentFileId.value = record.fileId || record.filename
  loadedParsedText.value = record.parsedText || ''

  isAnalyzing.value = false
  isTranslatingTitle.value = false
  streamingModule.value = null
  rightPanelMode.value = 'chat'

  if (!paperTitleZh.value) {
    translateCurrentTitle({ recordId: record.id })
  }
}

function handleNewUpload() {
  currentRecordId.value = null
  paperTitle.value = ''
  paperTitleZh.value = ''
  paperType.value = null
  analysisResult.value = null
  chatHistory.value = []
  currentFileId.value = null
  loadedParsedText.value = ''
  isTranslatingTitle.value = false
  titleTranslationRequestId += 1
  streamingModule.value = null
  rightPanelMode.value = 'idle'
}

async function handleSendMessage(text, setStreaming) {
  const minimaxKey = getMinimaxKey()
  if (!minimaxKey && appMode.value === 'admin') {
    error('请先配置 Minimax API Key')
    return
  }

  chatHistory.value.push({ role: 'user', content: text })
  chatHistory.value.push({ role: 'assistant', content: '' })

  setStreaming(true)

  try {
    const formData = new FormData()
    formData.append('file_id', currentFileId.value)
    formData.append('question', text)
    formData.append('chat_history', JSON.stringify(chatHistory.value.slice(1, -1)))
    formData.append('minimax_key', minimaxKey || 'unused') // Guest mode uses admin key on server
    if (loadedParsedText.value) {
      formData.append('parsed_text', loadedParsedText.value)
    }

    // Add guest token header if in guest mode
    const headers = withNgrokHeaders()
    if (appMode.value === 'guest') {
      headers['X-Guest-Token'] = getGuestToken()
    }

    const response = await fetch(apiUrl('/api/chat'), {
      method: 'POST',
      headers,
      body: formData
    })

    if (!response.ok) throw new Error('问答请求失败')

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let assistantMessage = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      const chunk = decoder.decode(value)
      const lines = chunk.split('\n')
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6).trim()
          if (data) {
            assistantMessage += data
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
    chatHistory.value.pop()
    chatHistory.value.pop()
  }
}

// Check login status on mount
onMounted(async () => {
  // Check admin status
  try {
    const status = await checkAdminStatus()
    if (status.is_configured) {
      const savedPassword = localStorage.getItem('papermind-admin-password')
      if (savedPassword) {
        adminPassword.value = savedPassword
        appMode.value = 'admin'
        return
      }
    }
  } catch (e) {
    console.error('Failed to check admin status:', e)
  }

  // Check guest token
  const guestToken = getGuestToken()
  if (guestToken) {
    const tokenInfo = getGuestTokenInfo()
    if (tokenInfo) {
      guestTokenInfo.value = tokenInfo
      appMode.value = 'guest'
      return
    }
  }

  // Show login page
  appMode.value = 'login'
})
</script>

<template>
  <!-- Login Page -->
  <LoginPage
    v-if="appMode === 'login'"
    @admin-login="handleAdminLogin"
    @guest-login="handleGuestLogin"
  />

  <!-- Admin Mode -->
  <div v-else-if="appMode === 'admin'" class="h-screen flex flex-col bg-gray-50">
    <!-- Top Navbar -->
    <header class="h-[52px] bg-white border-b border-gray-100 flex items-center justify-between px-4 flex-shrink-0">
      <div class="flex items-center gap-2">
        <FileText class="w-5 h-5 text-indigo-500" />
        <span class="font-semibold text-gray-800">PaperMind</span>
        <span class="text-xs text-gray-400 ml-2">房东模式</span>
      </div>
      <div class="flex items-center gap-2">
        <button
          @click="showAdminDashboard = true"
          class="px-3 py-1.5 text-sm text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors"
        >
          管理令牌
        </button>
        <button
          @click="openSettings"
          class="p-2 hover:bg-gray-100 rounded-lg transition-colors"
          title="设置"
        >
          <Settings class="w-5 h-5 text-gray-500" />
        </button>
        <button
          @click="handleLogout"
          class="px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
        >
          退出
        </button>
      </div>
    </header>

    <!-- Main Content -->
    <div class="flex-1 flex overflow-hidden">
      <!-- Left: History Panel -->
      <div
        :style="{ width: leftPanelWidth + 'px' }"
        class="flex-shrink-0 h-full transition-[width] duration-75"
        :class="{ 'transition-none': isResizing }"
      >
        <HistoryPanel
          ref="historyRef"
          :current-record-id="currentRecordId"
          @select-record="handleSelectRecord"
          @new-upload="handleNewUpload"
        />
      </div>

      <!-- Left Resize Handle -->
      <div
        class="w-1.5 flex-shrink-0 bg-gray-200 hover:bg-indigo-400 cursor-col-resize transition-colors"
        :class="{ 'bg-indigo-400': activeHandle === 'left' }"
        @mousedown.prevent="startResize('left')"
      ></div>

      <!-- Center: Content Area -->
      <div id="content-area" class="flex-1 overflow-hidden">
        <ContentArea
          :current-record="currentRecordId"
          :analysis-result="analysisResult"
          :is-analyzing="isAnalyzing"
          :paper-title="paperTitle"
          :paper-title-zh="paperTitleZh"
          :paper-type="paperType"
          :is-translating-title="isTranslatingTitle"
          :streaming-module="streamingModule"
          @file-selected="handleFileSelected"
          @new-upload="handleNewUpload"
          @error="error"
        />
      </div>

      <!-- Right Resize Handle -->
      <div
        class="w-1.5 flex-shrink-0 bg-gray-200 hover:bg-indigo-400 cursor-col-resize transition-colors"
        :class="{ 'bg-indigo-400': activeHandle === 'right' }"
        @mousedown.prevent="startResize('right')"
      ></div>

      <!-- Right: Log Panel / Chat Panel -->
      <div
        class="flex-shrink-0 p-4 bg-gray-50 transition-[width] duration-75 overflow-hidden"
        :class="{ 'transition-none': isResizing }"
        :style="{ width: rightPanelWidth + 'px' }"
      >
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

    <!-- Admin Dashboard -->
    <AdminDashboard
      v-if="showAdminDashboard"
      @close="showAdminDashboard = false"
    />

    <!-- Toast Container -->
    <ToastContainer :toasts="toasts" />
  </div>

  <!-- Guest Mode -->
  <div v-else-if="appMode === 'guest'" class="h-screen flex flex-col bg-gray-50">
    <!-- Guest Header -->
    <GuestHeader
      :token-info="guestTokenInfo"
      @logout="handleLogout"
      @refresh="handleGuestRefresh"
    />

    <!-- Main Content -->
    <div class="flex-1 flex overflow-hidden">
      <!-- Left: History Panel -->
      <div
        :style="{ width: leftPanelWidth + 'px' }"
        class="flex-shrink-0 h-full transition-[width] duration-75"
        :class="{ 'transition-none': isResizing }"
      >
        <HistoryPanel
          ref="historyRef"
          :current-record-id="currentRecordId"
          @select-record="handleSelectRecord"
          @new-upload="handleNewUpload"
        />
      </div>

      <!-- Left Resize Handle -->
      <div
        class="w-1.5 flex-shrink-0 bg-gray-200 hover:bg-indigo-400 cursor-col-resize transition-colors"
        :class="{ 'bg-indigo-400': activeHandle === 'left' }"
        @mousedown.prevent="startResize('left')"
      ></div>

      <!-- Center: Content Area -->
      <div id="content-area" class="flex-1 overflow-hidden">
        <ContentArea
          :current-record="currentRecordId"
          :analysis-result="analysisResult"
          :is-analyzing="isAnalyzing"
          :paper-title="paperTitle"
          :paper-title-zh="paperTitleZh"
          :paper-type="paperType"
          :is-translating-title="isTranslatingTitle"
          :streaming-module="streamingModule"
          @file-selected="handleFileSelected"
          @new-upload="handleNewUpload"
          @error="error"
        />
      </div>

      <!-- Right: Log Panel / Chat Panel -->
      <div class="w-[400px] flex-shrink-0 p-4 bg-gray-50">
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

    <!-- Toast Container -->
    <ToastContainer :toasts="toasts" />
  </div>
</template>
