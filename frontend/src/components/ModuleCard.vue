<script setup>
import { ref, watch, computed } from 'vue'
import { ChevronDown, ChevronRight } from 'lucide-vue-next'
import { renderMarkdown, getModuleIcon } from '../composables/useMarkdown.js'

const props = defineProps({
  title: {
    type: String,
    required: true
  },
  content: {
    type: String,
    default: ''
  },
  streaming: {
    type: Boolean,
    default: false
  },
  index: {
    type: Number,
    default: 0
  }
})

const isExpanded = ref(true)
const isTyping = ref(false)

// 渲染后的 HTML 内容
const renderedContent = computed(() => {
  if (!props.content) return ''
  return renderMarkdown(props.content)
})

// 获取模块图标名称
const iconName = computed(() => getModuleIcon(props.title))

watch(() => props.streaming, (streaming) => {
  if (!streaming) {
    isTyping.value = false
  }
})

watch(() => props.content, (newContent) => {
  if (newContent) {
    isTyping.value = true
  }
}, { immediate: true })

function toggleExpand() {
  isExpanded.value = !isExpanded.value
}
</script>

<template>
  <div class="module-card">
    <!-- Header -->
    <button
      @click="toggleExpand"
      class="card-header"
    >
      <component
        :is="isExpanded ? ChevronDown : ChevronRight"
        class="chevron-icon"
      />
      <span class="module-icon" v-html="getModuleIconSVG(iconName)"></span>
      <span class="card-title">{{ title }}</span>
      <span
        v-if="streaming && isTyping"
        class="streaming-indicator"
      >
        <span class="streaming-dot"></span>
        流式输出中...
      </span>
    </button>

    <!-- Content -->
    <Transition name="expand">
      <div
        v-show="isExpanded"
        class="card-content"
      >
        <div
          v-if="renderedContent"
          class="markdown-content"
          v-html="renderedContent"
        ></div>
        <div
          v-else-if="!streaming"
          class="empty-content"
        >
          暂无内容
        </div>
        <div
          v-if="streaming && isTyping"
          class="streaming-cursor"
        ></div>
      </div>
    </Transition>
  </div>
</template>

<script>
// 图标 SVG 映射
const iconSVGs = {
  'FileText': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><line x1="10" y1="9" x2="8" y2="9"/></svg>',
  'BookOpen': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>',
  'Lightbulb': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/></svg>',
  'FlaskConical': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2v6l2.5 5H17.5L15 16v6l-2.5-5H7.5L10 8V2"/><path d="M5 8h14"/></svg>',
  'BarChart3': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/></svg>',
  'Flag': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>',
  'Target': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>',
  'GitBranch': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/></svg>',
  'AlertCircle': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
  'Compass': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
  'Info': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
  'Settings': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>',
  'Database': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/></svg>',
  'MessageSquare': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
  'BookMarked': '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/><path d="M8 11h8"/><path d="M8 7h6"/></svg>'
}

function getModuleIconSVG(name) {
  return iconSVGs[name] || iconSVGs['FileText']
}

export default {
  methods: {
    getModuleIconSVG
  }
}
</script>

<style scoped>
.module-card {
  background: white;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(30, 58, 95, 0.08), 0 1px 2px rgba(30, 58, 95, 0.04);
  border: 1px solid rgba(30, 58, 95, 0.06);
  overflow: hidden;
  transition: box-shadow 0.25s ease, transform 0.2s ease;
}

.module-card:hover {
  box-shadow: 0 4px 12px rgba(30, 58, 95, 0.1), 0 2px 4px rgba(30, 58, 95, 0.06);
}

.card-header {
  width: 100%;
  padding: 1.1em 1.25em;
  display: flex;
  align-items: center;
  gap: 0.6em;
  background: linear-gradient(135deg, #fafbfc 0%, #f5f7fa 100%);
  border: none;
  border-bottom: 1px solid rgba(30, 58, 95, 0.06);
  cursor: pointer;
  text-align: left;
  transition: background-color 0.2s ease;
}

.card-header:hover {
  background: linear-gradient(135deg, #f5f7fa 0%, #eef1f5 100%);
}

.chevron-icon {
  width: 18px;
  height: 18px;
  color: var(--primary);
  flex-shrink: 0;
  transition: transform 0.2s ease;
}

.module-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
  border-radius: 8px;
  color: white;
  flex-shrink: 0;
  box-shadow: 0 2px 4px rgba(30, 58, 95, 0.2);
}

.module-icon :deep(svg) {
  width: 18px;
  height: 18px;
}

.card-title {
  font-family: 'Crimson Pro', 'Noto Serif SC', Georgia, serif;
  font-size: 1.15em;
  font-weight: 600;
  color: var(--text-primary);
  letter-spacing: 0.01em;
}

.streaming-indicator {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.5em;
  font-size: 0.8em;
  color: var(--primary);
  font-weight: 500;
}

.streaming-dot {
  width: 6px;
  height: 6px;
  background-color: var(--primary);
  border-radius: 50%;
  animation: pulse 1.5s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(0.85); }
}

.card-content {
  padding: 1.25em 1.5em 1.5em;
  background: white;
  min-height: 60px;
}

.empty-content {
  color: var(--text-muted);
  font-style: italic;
  text-align: center;
  padding: 1.5em 0;
  font-size: 0.95em;
}

/* 流式输出光标 */
.streaming-cursor {
  display: inline-block;
  width: 2px;
  height: 1.1em;
  background-color: var(--primary);
  margin-left: 2px;
  vertical-align: text-bottom;
  animation: blink 1s infinite;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

/* 展开/收起动画 */
.expand-enter-active,
.expand-leave-active {
  transition: all 0.3s ease;
  overflow: hidden;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  max-height: 0;
  padding-top: 0;
  padding-bottom: 0;
}

.expand-enter-to,
.expand-leave-from {
  opacity: 1;
  max-height: 500px;
}

/* Markdown 内容样式覆盖 */
.card-content :deep(.markdown-content) {
  font-size: 0.95em;
  line-height: 1.8;
}

.card-content :deep(.markdown-content p:last-child) {
  margin-bottom: 0;
}

/* 三线表在卡片内的适配 */
.card-content :deep(table) {
  font-size: 0.85em;
  margin: 1em 0;
}

.card-content :deep(th),
.card-content :deep(td) {
  padding: 0.5em 0.75em;
}
</style>