<script setup>
import { ref, computed } from 'vue'
import { FileText, Download, RefreshCw, CheckCircle, Loader } from 'lucide-vue-next'
import UploadZone from './UploadZone.vue'
import ModuleCard from './ModuleCard.vue'

const props = defineProps({
  currentRecord: {
    type: Object,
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
  paperType: {
    type: String,
    default: null
  },
  streamingModule: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['file-selected', 'export-pdf', 'new-upload', 'error'])

const fileInput = ref(null)

const modules = computed(() => {
  if (!props.analysisResult) return []

  if (props.paperType === 'research') {
    return [
      { key: '摘要', label: '摘要' },
      { key: '引言', label: '引言' },
      { key: '创新点', label: '创新点' },
      { key: '实验步骤', label: '实验步骤' },
      { key: '实验结果', label: '实验结果' },
      { key: '结论', label: '结论' }
    ]
  } else if (props.paperType === 'review') {
    return [
      { key: '核心主题', label: '核心主题' },
      { key: '发展脉络', label: '发展脉络' },
      { key: '当前挑战', label: '当前挑战' },
      { key: '未来展望', label: '未来展望' }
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

function handleExport() {
  emit('export-pdf')
}

function handleNewUpload() {
  emit('new-upload')
}

function triggerFileInput() {
  fileInput.value?.click()
}
</script>

<template>
  <div class="flex-1 h-full overflow-y-auto bg-gray-50 p-6">
    <!-- Empty state - show upload zone -->
    <div v-if="!hasContent && !isAnalyzing" class="h-full flex items-center justify-center">
      <div class="w-full max-w-lg">
        <UploadZone @file-selected="handleFileSelected" @error="(msg) => emit('error', msg)" />
      </div>
    </div>

    <!-- Analysis in progress -->
    <div v-else-if="isAnalyzing" class="max-w-3xl mx-auto">
      <!-- Header -->
      <div class="mb-6">
        <div class="flex items-center gap-3 mb-2">
          <FileText class="w-5 h-5 text-indigo-500" />
          <h1 class="text-xl font-semibold text-gray-800 truncate">
            {{ paperTitle || '正在解析...' }}
          </h1>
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
    <div v-else-if="hasContent" class="max-w-3xl mx-auto">
      <!-- Header -->
      <div class="mb-6 flex items-start justify-between">
        <div>
          <div class="flex items-center gap-3 mb-2">
            <FileText class="w-5 h-5 text-indigo-500" />
            <h1 class="text-xl font-semibold text-gray-800">
              {{ paperTitle }}
            </h1>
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
          @click="handleExport"
          :disabled="!hasContent || isAnalyzing"
          class="flex items-center gap-2 px-5 py-2.5 bg-indigo-500 hover:bg-indigo-600 disabled:bg-gray-300 disabled:cursor-not-allowed text-white text-sm font-medium rounded-lg transition-colors"
        >
          <Download class="w-4 h-4" />
          导出 PDF
        </button>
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
