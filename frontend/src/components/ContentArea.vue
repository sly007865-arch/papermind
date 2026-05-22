<script setup>
import { ref, computed } from 'vue'
import { FileText, RefreshCw, CheckCircle, Loader } from 'lucide-vue-next'
import UploadZone from './UploadZone.vue'
import ModuleCard from './ModuleCard.vue'

const props = defineProps({
  currentRecordId: {
    type: [String, Number],
    default: null
  },
  analysisResult: {
    type: Object,
    default: null
  },
  isAnalyzing: {
    type: Boolean,
    default: false
  },
  paperTitle: {
    type: String,
    default: ''
  },
  paperTitleZh: {
    type: String,
    default: ''
  },
  paperType: {
    type: String,
    default: null
  },
  isTranslatingTitle: {
    type: Boolean,
    default: false
  },
  streamingModule: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['file-selected', 'new-upload', 'error'])

const fileInput = ref(null)

const modules = computed(() => {
  if (!props.analysisResult) return []

  if (props.paperType === 'research') {
    return [
      { key: '核心洞察', label: '核心洞察' },
      { key: '概念对齐与术语表', label: '概念对齐与术语表' },
      { key: '研究动机与问题定义', label: '研究动机与问题定义' },
      { key: '核心方法论重构', label: '核心方法论重构' },
      { key: '实验设计与实证数据', label: '实验设计与实证数据' },
      { key: '局限性与科研启发', label: '局限性与科研启发' }
    ]
  } else if (props.paperType === 'review') {
    return [
      { key: '综述边界与核心议题', label: '综述边界与核心议题' },
      { key: '领域发展脉络图', label: '领域发展脉络图' },
      { key: '核心分类学与流派对比', label: '核心分类学与流派对比' },
      { key: '当前核心挑战与瓶颈', label: '当前核心挑战与瓶颈' },
      { key: '黄金研究方向研判', label: '黄金研究方向研判' }
    ]
  }
  return []
})

const hasContent = computed(() => {
  return props.paperTitle && props.analysisResult
})

function handleFileSelected(file) {
  emit('file-selected', file)
}

function handleNewUpload() {
  emit('new-upload')
}

function triggerFileInput() {
  fileInput.value?.click()
}
</script>

<template>
  <div class="flex-1 h-full overflow-y-auto bg-gray-50">
    <!-- Empty state - show upload zone -->
    <div v-if="!hasContent && !isAnalyzing" class="h-full flex items-center justify-center p-6">
      <div class="w-full max-w-lg">
        <UploadZone @file-selected="handleFileSelected" @error="(msg) => emit('error', msg)" />
      </div>
    </div>

    <!-- Analysis in progress -->
    <div v-else-if="isAnalyzing" class="max-w-3xl mx-auto p-6">
      <!-- Header -->
      <div class="mb-6">
        <div class="flex items-start gap-3 mb-3">
          <FileText class="w-5 h-5 text-indigo-500 mt-1 flex-shrink-0" />
          <div class="min-w-0">
            <h1 class="text-xl font-semibold text-gray-800 leading-snug break-words">
              {{ paperTitle || '正在解析...' }}
            </h1>
            <p v-if="paperTitleZh" class="mt-1 text-base font-medium text-gray-600 leading-relaxed break-words">
              {{ paperTitleZh }}
            </p>
            <p v-else-if="isTranslatingTitle" class="mt-1 text-sm text-gray-400">
              中文标题生成中...
            </p>
          </div>
        </div>
        <div class="flex items-center gap-3">
          <span
            v-if="paperType"
            :class="[
              'text-xs px-2 py-1 rounded',
              paperType === 'research' ? 'bg-blue-100 text-blue-600' : 'bg-purple-100 text-purple-600'
            ]"
          >
            {{ paperType === 'research' ? '研究型' : '综述型' }}
          </span>
          <div class="flex items-center gap-1.5 text-sm text-indigo-500">
            <Loader class="w-4 h-4 animate-spin" />
            <span>分析中...</span>
          </div>
        </div>
      </div>

      <!-- Module cards -->
      <div class="space-y-4">
        <ModuleCard
          v-for="(module, index) in modules"
          :key="module.key"
          :title="module.label"
          :content="analysisResult?.[module.key] || ''"
          :streaming="streamingModule === module.key"
          :index="index"
        />
      </div>
    </div>

    <!-- Analysis complete -->
    <div v-else-if="hasContent" class="max-w-3xl mx-auto p-6">
      <!-- Header -->
      <div class="mb-6 flex items-start justify-between">
        <div>
          <div class="flex items-start gap-3 mb-3">
            <FileText class="w-5 h-5 text-indigo-500 mt-1 flex-shrink-0" />
            <div class="min-w-0">
              <h1 class="text-xl font-semibold text-gray-800 leading-snug break-words">
                {{ paperTitle }}
              </h1>
              <p v-if="paperTitleZh" class="mt-1 text-base font-medium text-gray-600 leading-relaxed break-words">
                {{ paperTitleZh }}
              </p>
              <p v-else-if="isTranslatingTitle" class="mt-1 text-sm text-gray-400">
                中文标题生成中...
              </p>
            </div>
          </div>
          <div class="flex items-center gap-3">
            <span
              v-if="paperType"
              :class="[
                'text-xs px-2 py-1 rounded',
                paperType === 'research' ? 'bg-blue-100 text-blue-600' : 'bg-purple-100 text-purple-600'
              ]"
            >
              {{ paperType === 'research' ? '研究型' : '综述型' }}
            </span>
            <div class="flex items-center gap-1.5 text-sm text-emerald-600">
              <CheckCircle class="w-4 h-4" />
              <span>分析完成</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Module cards -->
      <div class="space-y-4">
        <ModuleCard
          v-for="(module, index) in modules"
          :key="module.key"
          :title="module.label"
          :content="analysisResult?.[module.key] || ''"
          :index="index"
        />
      </div>

      <!-- Bottom actions -->
      <div class="mt-8 flex items-center justify-center gap-4">
        <button
          @click="handleNewUpload"
          class="flex items-center gap-2 px-5 py-2.5 bg-white hover:bg-gray-50 text-gray-700 text-sm font-medium rounded-lg border border-gray-200 transition-colors"
        >
          <RefreshCw class="w-4 h-4" />
          新上传
        </button>
      </div>
    </div>
  </div>
</template>
