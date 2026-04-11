<script setup>
import { ref, watch, computed } from 'vue'
import { ChevronDown, ChevronRight } from 'lucide-vue-next'
import { renderMarkdown, getModuleIcon, getIconSvg } from '../composables/useMarkdown.js'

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

// 获取图标 SVG
const iconSvg = computed(() => getIconSvg(iconName.value))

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
  <div class="module-card" :style="{ '--delay': `${index * 80}ms` }">
    <!-- Header -->
    <button
      @click="toggleExpand"
      class="card-header"
    >
      <span class="chevron-wrapper">
        <ChevronDown v-if="isExpanded" class="chevron-icon" />
        <ChevronRight v-else class="chevron-icon" />
      </span>
      <span class="module-icon" v-html="iconSvg"></span>
      <span class="card-title">{{ title }}</span>
      <span
        v-if="streaming && isTyping"
        class="streaming-badge"
      >
        <span class="streaming-dot"></span>
        生成中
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

<style scoped>
.module-card {
  background: white;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgba(30, 58, 95, 0.06), 0 1px 2px rgba(30, 58, 95, 0.04);
  border: 1px solid rgba(30, 58, 95, 0.08);
  transition: box-shadow 0.3s ease, transform 0.25s ease;
  animation: card-enter 0.5s ease backwards;
  animation-delay: var(--delay);
  /* 确保 sticky header 有正确的 z-index 层叠上下文 */
  position: relative;
}

@keyframes card-enter {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.module-card:hover {
  box-shadow: 0 8px 24px rgba(30, 58, 95, 0.1), 0 4px 8px rgba(30, 58, 95, 0.06);
}

.card-header {
  position: sticky;
  top: 0;
  z-index: 10;
  width: 100%;
  padding: 1rem 1.25rem;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  background: linear-gradient(135deg, #fafbfc 0%, #f5f7fa 100%);
  border: none;
  border-bottom: 1px solid rgba(30, 58, 95, 0.06);
  border-radius: 12px 12px 0 0;
  cursor: pointer;
  text-align: left;
  transition: background-color 0.2s ease, box-shadow 0.2s ease;
  box-shadow: 0 1px 3px rgba(30, 58, 95, 0.04);
}

.card-header:hover {
  background: linear-gradient(135deg, #f5f7fa 0%, #eef1f5 100%);
}

.chevron-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  flex-shrink: 0;
}

.chevron-icon {
  width: 18px;
  height: 18px;
  color: var(--primary);
  transition: transform 0.25s ease;
}

.module-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-light) 100%);
  border-radius: 10px;
  color: white;
  flex-shrink: 0;
  box-shadow: 0 2px 6px rgba(30, 58, 95, 0.25);
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.module-icon :deep(svg) {
  width: 18px;
  height: 18px;
}

.card-header:hover .module-icon {
  transform: scale(1.05);
  box-shadow: 0 4px 10px rgba(30, 58, 95, 0.3);
}

.card-title {
  font-family: 'Crimson Pro', 'Noto Serif SC', Georgia, serif;
  font-size: 1.15em;
  font-weight: 600;
  color: var(--text-primary);
  letter-spacing: 0.01em;
}

.streaming-badge {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.4em;
  font-size: 0.75em;
  font-weight: 500;
  color: var(--primary);
  background: var(--primary-lighter);
  padding: 0.3em 0.75em;
  border-radius: 20px;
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
  50% { opacity: 0.5; transform: scale(0.8); }
}

.card-content {
  padding: 1.25rem 1.5rem 1.5rem;
  background: white;
  min-height: 60px;
  overflow: hidden;
  border-radius: 0 0 12px 12px;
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
  transition: all 0.35s ease;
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
  max-height: 2000px;
}

/* Markdown 内容样式覆盖 */
.card-content :deep(.markdown-content) {
  font-size: 0.95em;
  line-height: 1.8;
  color: var(--text-secondary);
}

.card-content :deep(.markdown-content p:last-child) {
  margin-bottom: 0;
}

/* 三线表在卡片内的适配 */
.card-content :deep(.three-line-table) {
  font-size: 0.85em;
  margin: 1em 0;
}

.card-content :deep(th),
.card-content :deep(td) {
  padding: 0.6em 0.85em;
}
</style>
