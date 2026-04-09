# 技术架构文档

> 项目：PaperMind — 硕博文献智能阅读系统
> 开发工具：Cursor + Claude Code
> 状态：✅ 已确认

---

## 一、技术栈

| 层级 | 技术选择 | 选择理由 |
|------|----------|----------|
| 前端框架 | Vue 3 + Vite | 组件化支持好，适合多区域联动的复杂交互 |
| UI 组件库 | Tailwind CSS | 快速实现深色主题，原子类灵活定制 |
| 图标库 | Lucide Icons | 轻量、风格统一 |
| 流式输出 | SSE（EventSource） | 原生支持，无需额外库，实现打字机效果 |
| PDF 导出 | jsPDF + html2canvas | 成熟方案，直接将内容区渲染为 PDF |
| 数据存储 | localStorage + IndexedDB（Dexie.js） | localStorage 存 Key 和轻量配置；IndexedDB 存历史记录全文 |
| 后端框架 | Python + FastAPI | 轻量、启动快，用于调用 LlamaParse SDK |
| 文档解析 | LlamaParse Python SDK | 官方 SDK，解析精度高 |
| 大模型调用 | Minimax M2.7（HTTP API） | 支持 SSE 流式输出，后端转发给前端 |

---

## 二、项目结构

```
papermind/
├── frontend/                  # 前端（Vue 3 + Vite）
│   ├── src/
│   │   ├── components/
│   │   │   ├── HistoryPanel.vue      # 左侧历史记录栏
│   │   │   ├── ContentArea.vue       # 中间内容区（上传 + 分析结果）
│   │   │   ├── LogPanel.vue          # 右侧终端日志区
│   │   │   ├── ChatPanel.vue         # 右侧 AI 问答区
│   │   │   ├── ModuleCard.vue        # 分析模块卡片（摘要/引言等）
│   │   │   ├── UploadZone.vue        # 拖拽上传区
│   │   │   └── SettingsModal.vue     # 设置弹窗
│   │   ├── App.vue                   # 根组件，三栏布局
│   │   ├── main.js
│   │   └── api.js                    # 封装后端接口调用
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
│
├── backend/                   # 后端（Python + FastAPI）
│   ├── main.py                # FastAPI 入口，定义所有路由
│   ├── parser.py              # LlamaParse 调用封装
│   ├── analyzer.py            # Minimax M2.7 调用封装（分析 + 问答）
│   ├── storage.py             # 本地历史记录文件读写
│   ├── requirements.txt       # Python 依赖
│   └── uploads/               # 临时存放上传的 PDF 文件
│
├── PRDS/                      # 产品文档
│   ├── requirements.md
│   ├── PRD.md
│   ├── UI.md
│   └── tech.md
│
└── README.md                  # 启动说明
```

---

## 三、数据结构

### localStorage 存储内容
```js
localStorage.getItem('papermind-minimax-key')   // Minimax API Key
localStorage.getItem('papermind-llama-key')      // LlamaParse API Key
```

### IndexedDB 历史记录结构（通过 Dexie.js 操作）
```json
{
  "id": "uuid-xxxx",
  "title": "Attention Is All You Need",
  "filename": "attention.pdf",
  "type": "research",
  "date": "2026-04-09T10:30:00Z",
  "result": {
    "摘要": "本文提出了一种...",
    "引言": "近年来...",
    "创新点": "1. 完全基于注意力机制...",
    "实验步骤": "在 WMT 数据集上...",
    "实验结果": "BLEU 得分达到...",
    "结论": "本文证明了..."
  },
  "chatHistory": [
    { "role": "user", "content": "这篇论文的创新点是什么？" },
    { "role": "assistant", "content": "该论文的核心创新在于..." }
  ]
}
```

### 综述型 result 结构
```json
{
  "核心主题": "...",
  "发展脉络": "...",
  "当前挑战": "...",
  "未来展望": "..."
}
```

---

## 四、系统架构与数据流

```
用户上传 PDF
    │
    ▼
frontend（Vue 3）
    │  POST /api/upload（multipart/form-data）
    ▼
backend（FastAPI）
    │
    ├─→ parser.py
    │       │  调用 LlamaParse SDK
    │       ▼
    │   LlamaParse Cloud API
    │       │  返回结构化文本
    │       ▼
    ├─→ analyzer.py
    │       │  调用 Minimax M2.7 API
    │       │  Step1: 判断文献类型（research/review）
    │       │  Step2: 按类型逐模块提取内容（流式）
    │       ▼
    │   SSE 流式推送给前端
    │       │
    ▼       ▼
frontend 实时渲染日志 + 内容卡片

处理完成后：
用户在右侧输入问题
    │
    ▼
POST /api/chat（携带论文文本 + 问题 + 历史对话）
    │
    ▼
analyzer.py → Minimax M2.7（流式）
    │
    ▼
SSE 流式返回给前端 → 问答气泡逐字渲染
```

---

## 五、关键实现说明

### 5.1 LlamaParse 调用（backend/parser.py）
```python
from llama_parse import LlamaParse

def parse_pdf(file_path: str, api_key: str) -> str:
    parser = LlamaParse(api_key=api_key, result_type="markdown")
    documents = parser.load_data(file_path)
    return "\n".join([doc.text for doc in documents])
```

### 5.2 Minimax M2.7 流式调用（backend/analyzer.py）
```python
import httpx

MINIMAX_API_URL = "https://api.minimax.chat/v1/text/chatcompletion_v2"

async def stream_analyze(text: str, prompt: str, api_key: str):
    async with httpx.AsyncClient() as client:
        async with client.stream("POST", MINIMAX_API_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "MiniMax-M2",
                "stream": True,
                "messages": [
                    {"role": "system", "content": "你是一个专业的学术论文分析助手"},
                    {"role": "user", "content": f"{prompt}\n\n论文内容：\n{text}"}
                ]
            }
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    yield line
```

### 5.3 前端 SSE 接收（frontend/src/api.js）
```js
export function streamAnalyze(fileId, minimaxKey, onLog, onContent, onDone) {
  const es = new EventSource(`/api/analyze?file_id=${fileId}&key=${minimaxKey}`)
  es.addEventListener('log', e => onLog(e.data))
  es.addEventListener('content', e => onContent(JSON.parse(e.data)))
  es.addEventListener('done', () => { es.close(); onDone() })
  es.onerror = () => es.close()
}
```

### 5.4 文献类型判断 Prompt
```
请判断以下学术论文属于哪种类型，只回答 "research" 或 "review"：
- research（研究型）：提出新方法、新模型、新实验，有具体实验数据
- review（综述型）：系统梳理某领域已有研究，无原创实验

论文前2000字：{text[:2000]}
```

### 5.5 PDF 导出（前端 jsPDF + html2canvas）
```js
import jsPDF from 'jspdf'
import html2canvas from 'html2canvas'

async function exportPDF(title) {
  const el = document.getElementById('content-area')
  const canvas = await html2canvas(el)
  const pdf = new jsPDF('p', 'mm', 'a4')
  pdf.addImage(canvas.toDataURL(), 'PNG', 10, 10, 190, 0)
  pdf.save(`${title}_分析报告.pdf`)
}
```

### 5.6 右侧面板状态切换
```js
const rightPanelMode = ref('idle')  // 'idle' | 'log' | 'chat'

function onUpload() { rightPanelMode.value = 'log' }

function onAnalysisDone() {
  setTimeout(() => { rightPanelMode.value = 'chat' }, 3000)
}
```

---

## 六、API 接口清单

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/upload` | 上传 PDF，返回 file_id |
| GET | `/api/analyze` | SSE 流式分析（日志 + 内容） |
| POST | `/api/chat` | SSE 流式 AI 问答 |

---

## 七、API Key 管理规范

- **严禁在任何代码文件中硬编码 API Key**
- 前端从 localStorage 读取后随每次请求发送给后端
- 后端不存储 Key，每次请求用完即丢
```js
const minimaxKey = localStorage.getItem('papermind-minimax-key')
const llamaKey = localStorage.getItem('papermind-llama-key')
```

---

## 八、本地启动说明

```bash
# 1. 启动后端
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# 2. 启动前端
cd frontend
npm install
npm run dev

# 3. 打开浏览器访问
http://localhost:5173
```

---

## 九、开发注意事项（给 Claude Code 的提示）

- 使用 Vue 3 `<script setup>` 语法，不使用 Options API
- Tailwind CSS 通过 Vite 插件引入，不使用 CDN Play 版本
- 所有 API 调用统一封装在 `frontend/src/api.js`，组件不直接 fetch
- 后端 FastAPI 需开启 CORS，允许前端 `localhost:5173` 跨域访问
- LlamaParse SDK 为异步调用，使用 `async/await` 处理
- Minimax 流式响应使用 SSE 格式，FastAPI 用 `StreamingResponse` 返回
- IndexedDB 通过 Dexie.js 操作，不直接使用原生 IndexedDB API
- jsPDF 导出时需引入中文字体包，推荐 `jspdf` + `jspdf-autotable`
- 历史记录中论文全文不存入 IndexedDB，仅存分析结果，避免数据过大
