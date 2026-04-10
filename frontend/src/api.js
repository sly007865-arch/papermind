// API Key 管理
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

// 获取指定 file_id 的解析文本
export async function getParsedText(fileId) {
  const response = await fetch(`/api/parsed-text/${fileId}`)
  if (!response.ok) {
    throw new Error('获取解析文本失败')
  }
  const data = await response.json()
  return data.text
}

// 删除历史记录
export async function deleteHistoryRecord(id) {
  return await db.history.delete(id)
}

// 清空所有历史
export async function clearAllHistory() {
  return await db.history.clear()
}

// 上传 PDF 文件
export async function uploadPDF(file, llamaKey) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('llama_key', llamaKey)

  const response = await fetch('/api/upload', {
    method: 'POST',
    body: formData
  })

  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.detail || '上传失败')
  }

  return await response.json()
}

// SSE 流式分析
// 后端发送的事件格式：
// data: {"type": "type", "content": "research"}\n\n
// data: {"type": "module", "content": "摘要"}\n\n
// data: {"type": "content", "module": "摘要", "content": "..."}\n\n
// data: {"type": "done"}\n\n
// data: {"type": "error", "content": "错误信息"}\n\n
export function streamAnalyze(fileId, minimaxKey, onLog, onContent, onDone, onError) {
  const es = new EventSource(`/api/analyze?file_id=${fileId}&minimax_key=${encodeURIComponent(minimaxKey)}`)

  // 处理所有 data 事件
  es.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data)

      switch (data.type) {
        case 'type':
          onContent(data)  // { type: 'type', content: 'research' }
          break
        case 'module':
          onContent(data)  // { type: 'module', content: '摘要' }
          break
        case 'content':
          onContent(data)  // { type: 'content', module: '摘要', content: '...' }
          break
        case 'done':
          onDone()
          break
        case 'error':
          onError(data.content || '未知错误')
          break
        default:
          // 未知类型，当作日志处理
          onLog(e.data)
      }
    } catch (err) {
      // JSON 解析失败，当作日志处理
      onLog(e.data)
    }
  }

  es.onerror = () => {
    es.close()
    onError('SSE 连接失败')
  }

  return es
}
