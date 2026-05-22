// API Key 管理
const DEFAULT_API_BASE_URL = 'https://papermind-backend-73st.onrender.com'
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL).replace(/\/$/, '')

export function apiUrl(path) {
  if (!API_BASE_URL) return path
  return `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`
}

export function withNgrokHeaders(headers = {}) {
  return {
    'ngrok-skip-browser-warning': 'true',
    ...headers
  }
}

async function parseResponsePayload(response) {
  const text = await response.text()
  if (!text) return {}

  try {
    return JSON.parse(text)
  } catch {
    return { message: text }
  }
}

async function responseError(response, fallback) {
  const data = await parseResponsePayload(response)
  return new Error(data.error || data.detail || data.message || `${fallback}（HTTP ${response.status}）`)
}

export function getMinimaxKey() {
  return localStorage.getItem('papermind-minimax-key') || ''
}

export function setMinimaxKey(key) {
  localStorage.setItem('papermind-minimax-key', key)
}

export function getLlamaKey() {
  return localStorage.getItem('papermind-llama-key') || ''
}

export function setLlamaKey(key) {
  localStorage.setItem('papermind-llama-key', key)
}

// IndexedDB 历史记录管理 (通过 Dexie.js)
import Dexie from 'dexie'

const db = new Dexie('PaperMindDB')
// 使用时间戳作为主键，避免 auto-increment 问题
db.version(1).stores({
  history: 'id, title, filename, type, date'
})

// v2: 添加 parsedText 和 fileId 字段
db.version(2).stores({
  history: 'id, title, filename, type, date, parsedText, fileId'
}).upgrade(tx => {
  // 旧版本数据不需要迁移，新字段默认为空
  return tx.history.toCollection()
})

export { db }

// 保存分析记录
export async function saveHistoryRecord(record) {
  const id = Date.now()
  const validRecord = {
    id,
    title: String(record.title || '未命名'),
    filename: String(record.filename || ''),
    type: String(record.type || 'research'),
    result: record.result || {},
    chatHistory: record.chatHistory || [],
    date: new Date().toISOString(),
    translatedTitle: String(record.translatedTitle || ''),
    parsedText: record.parsedText || ''
  }
  return await db.history.add(validRecord)
}

// 获取所有历史记录（按时间倒序）
export async function getHistoryRecords() {
  return await db.history.orderBy('date').reverse().toArray()
}

// 获取单条历史记录
export async function getHistoryRecord(id) {
  return await db.history.get(id)
}

// 更新历史记录局部字段
export async function updateHistoryRecord(id, changes) {
  return await db.history.update(id, changes)
}

// 获取指定 file_id 的解析文本
export async function getParsedText(fileId) {
  const response = await fetch(apiUrl(`/api/parsed-text/${fileId}`), {
    headers: withNgrokHeaders()
  })
  if (!response.ok) {
    throw await responseError(response, '获取解析文本失败')
  }
  const data = await parseResponsePayload(response)
  return data.text
}

// 翻译论文标题
export async function translateTitle(title, minimaxKey = '', guestToken = '') {
  const normalizedTitle = String(title || '').trim()
  if (!normalizedTitle) return ''

  const formData = new FormData()
  formData.append('title', normalizedTitle)
  formData.append('minimax_key', minimaxKey || 'unused')

  const headers = guestToken
    ? withNgrokHeaders({ 'X-Guest-Token': guestToken })
    : withNgrokHeaders()

  const response = await fetch(apiUrl('/api/translate-title'), {
    method: 'POST',
    headers,
    body: formData
  })

  if (!response.ok) {
    throw await responseError(response, '标题翻译失败')
  }

  const data = await parseResponsePayload(response)
  return data.translated_title || ''
}

// 删除历史记录
export async function deleteHistoryRecord(id) {
  return await db.history.delete(id)
}

// 清空所有历史
export async function clearAllHistory() {
  return await db.history.clear()
}

// ============ 认证相关 ============

export function getAdminPassword() {
  return localStorage.getItem('papermind-admin-password') || ''
}

export function getGuestToken() {
  return localStorage.getItem('papermind-guest-token') || ''
}

export function getGuestTokenInfo() {
  const info = localStorage.getItem('papermind-guest-token-info')
  return info ? JSON.parse(info) : null
}

export async function checkAdminStatus() {
  const response = await fetch(apiUrl('/api/auth/admin/status'), {
    headers: withNgrokHeaders()
  })
  return await parseResponsePayload(response)
}

export async function adminLogin(password) {
  const response = await fetch(apiUrl('/api/auth/admin/login'), {
    method: 'POST',
    headers: withNgrokHeaders({ 'Content-Type': 'application/x-www-form-urlencoded' }),
    body: new URLSearchParams({ password })
  })
  if (!response.ok) {
    throw await responseError(response, '登录失败')
  }
  return await parseResponsePayload(response)
}

export async function adminConfig(password, minimaxKey, llamaKey, isInitialSetup = false) {
  const response = await fetch(apiUrl('/api/auth/admin/config'), {
    method: 'POST',
    headers: withNgrokHeaders({ 'Content-Type': 'application/x-www-form-urlencoded' }),
    body: new URLSearchParams({
      password,
      minimax_key: minimaxKey,
      llama_key: llamaKey,
      is_initial_setup: isInitialSetup.toString()
    })
  })
  if (!response.ok) {
    throw await responseError(response, '配置失败')
  }
  return await parseResponsePayload(response)
}

export async function verifyGuestToken(token) {
  const response = await fetch(apiUrl('/api/auth/guest/verify'), {
    method: 'POST',
    headers: withNgrokHeaders({ 'Content-Type': 'application/x-www-form-urlencoded' }),
    body: new URLSearchParams({ token })
  })
  if (!response.ok) {
    throw await responseError(response, '令牌无效')
  }
  return await parseResponsePayload(response)
}

// ============ 房东模式 API ============

// 上传 PDF 文件（房东模式）
export async function uploadPDF(file, llamaKey) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('llama_key', llamaKey)

  const response = await fetch(apiUrl('/api/upload'), {
    method: 'POST',
    headers: withNgrokHeaders(),
    body: formData
  })

  if (!response.ok) {
    throw await responseError(response, '上传失败')
  }

  return await parseResponsePayload(response)
}

// SSE 流式分析
// 后端发送的事件格式：
// data: {"type": "type", "content": "research"}\n\n
// data: {"type": "module", "content": "摘要"}\n\n
// data: {"type": "content", "module": "摘要", "content": "..."}\n\n
// data: {"type": "done"}\n\n
// data: {"type": "error", "content": "错误信息"}\n\n
export function streamAnalyze(fileId, minimaxKey, onLog, onContent, onDone, onError) {
  return streamAnalyzeFetch(fileId, minimaxKey, {}, onLog, onContent, onDone, onError)
}

function handleAnalyzeMessage(rawData, onLog, onContent, onDone, onError) {
  try {
    const data = JSON.parse(rawData)

    switch (data.type) {
      case 'type':
        onContent(data)
        return false
      case 'module':
        onContent(data)
        return false
      case 'content':
        onContent(data)
        return false
      case 'done':
        onDone()
        return true
      case 'error':
        onError(data.content || '未知错误')
        return true
      default:
        onLog(rawData)
        return false
    }
  } catch (err) {
    onLog(rawData)
    return false
  }
}

function consumeSSEBuffer(buffer, onMessage) {
  const events = buffer.split(/\r?\n\r?\n/)
  const pending = events.pop() || ''

  for (const event of events) {
    const data = event
      .split(/\r?\n/)
      .filter(line => line.startsWith('data:'))
      .map(line => line.slice(5).trimStart())
      .join('\n')

    if (data) {
      onMessage(data)
    }
  }

  return pending
}

function streamAnalyzeFetch(fileId, minimaxKey, headers, onLog, onContent, onDone, onError) {
  const url = apiUrl(`/api/analyze?file_id=${fileId}&minimax_key=${encodeURIComponent(minimaxKey)}`)
  const controller = new AbortController()

  fetch(url, {
    headers: withNgrokHeaders(headers),
    signal: controller.signal
  }).then(async response => {
  if (!response.ok) {
    let message = `分析请求失败：${response.status}`
    try {
        const data = await parseResponsePayload(response)
        message = data.error || data.detail || message
      } catch (err) {
        message = err.message || message
      }
      onError(message)
      return
    }

    const reader = response.body?.getReader()
    if (!reader) {
      onError('浏览器不支持流式读取响应')
      return
    }

    const decoder = new TextDecoder()
    let buffer = ''
    let closed = false

    while (!closed) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      buffer = consumeSSEBuffer(buffer, data => {
        closed = handleAnalyzeMessage(data, onLog, onContent, onDone, onError)
        if (closed) {
          controller.abort()
        }
      })
    }

    buffer += decoder.decode()
    if (!closed && buffer.trim()) {
      consumeSSEBuffer(`${buffer}\n\n`, data => {
        closed = handleAnalyzeMessage(data, onLog, onContent, onDone, onError)
      })
    }
  }).catch(err => {
    if (err.name !== 'AbortError') {
      onError(err.message || 'SSE 连接失败')
    }
  })

  return {
    close() {
      controller.abort()
    }
  }
}

// ============ 租客模式 API ============

// 租客上传 PDF（使用房东的 API Key）
export async function guestUpload(file) {
  const token = getGuestToken()
  const formData = new FormData()
  formData.append('file', file)

  const response = await fetch(apiUrl('/api/guest/upload'), {
    method: 'POST',
    headers: withNgrokHeaders({
      'X-Guest-Token': token
    }),
    body: formData
  })

  if (!response.ok) {
    throw await responseError(response, '上传失败')
  }

  return await parseResponsePayload(response)
}

// 租客 SSE 流式分析（使用房东的 API Key）
export function guestStreamAnalyze(fileId, onLog, onContent, onDone, onError) {
  const token = getGuestToken()
  return streamAnalyzeFetch(fileId, 'unused', { 'X-Guest-Token': token }, onLog, onContent, onDone, onError)
}

// 获取租客状态
export async function getGuestStatus() {
  const token = getGuestToken()
  const response = await fetch(apiUrl('/api/guest/status'), {
    headers: withNgrokHeaders({ 'X-Guest-Token': token })
  })
  if (!response.ok) {
    throw await responseError(response, '获取状态失败')
  }
  return await parseResponsePayload(response)
}
