<script setup>
import { ref, onMounted } from 'vue'
import { Trash2, FileText, Plus } from 'lucide-vue-next'
import { getHistoryRecords, deleteHistoryRecord } from '../api.js'

const props = defineProps({
  currentRecordId: {
    type: [String, Number],
    default: null
  }
})

const emit = defineEmits(['select-record', 'new-upload'])

const records = ref([])
const loading = ref(true)

async function loadHistory() {
  loading.value = true
  try {
    records.value = await getHistoryRecords()
  } catch (e) {
    console.error('Failed to load history:', e)
  } finally {
    loading.value = false
  }
}

async function handleDelete(e, id) {
  e.stopPropagation()
  try {
    await deleteHistoryRecord(id)
    await loadHistory()
  } catch (err) {
    console.error('Delete failed:', err)
  }
}

function selectRecord(record) {
  emit('select-record', record)
}

function handleNewUpload() {
  emit('new-upload')
}

onMounted(() => {
  loadHistory()
})

defineExpose({ loadHistory })
</script>

<template>
  <div class="w-full h-full bg-gray-50 border-r border-gray-100 flex flex-col overflow-hidden">
    <!-- Header -->
    <div class="px-4 py-3 border-b border-gray-100">
      <h2 class="text-sm font-semibold text-gray-500 uppercase tracking-wide">
        历史记录
      </h2>
    </div>

    <!-- List -->
    <div class="flex-1 overflow-y-auto py-2">
      <div v-if="loading" class="px-4 py-8 text-center text-gray-400 text-sm">
        加载中...
      </div>

      <div v-else-if="records.length === 0" class="px-4 py-8 text-center">
        <FileText class="w-8 h-8 mx-auto mb-2 text-gray-300" />
        <p class="text-sm text-gray-400">暂无记录</p>
      </div>

      <button
        v-for="record in records"
        :key="record.id"
        @click="selectRecord(record)"
        :class="[
          'w-full px-4 py-3 text-left hover:bg-gray-100 transition-colors group relative',
          currentRecordId === record.id ? 'bg-indigo-50' : ''
        ]"
      >
        <div class="pr-6">
          <p class="text-sm font-medium text-gray-700 truncate mb-1">
            {{ record.title || '未命名论文' }}
          </p>
          <div class="flex items-center gap-2">
            <span
              :class="[
                'text-xs px-1.5 py-0.5 rounded',
                record.type === 'research'
                  ? 'bg-blue-100 text-blue-600'
                  : 'bg-purple-100 text-purple-600'
              ]"
            >
              {{ record.type === 'research' ? '研究型' : '综述型' }}
            </span>
            <span class="text-xs text-gray-400">
              {{ new Date(record.date).toLocaleDateString('zh-CN') }}
            </span>
          </div>
        </div>

        <!-- Delete button -->
        <button
          @click="(e) => handleDelete(e, record.id)"
          class="absolute right-2 top-1/2 -translate-y-1/2 p-1 text-gray-400 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"
        >
          <Trash2 class="w-4 h-4" />
        </button>
      </button>
    </div>

    <!-- New Upload Button -->
    <div class="p-3 border-t border-gray-100">
      <button
        @click="handleNewUpload"
        class="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-indigo-500 hover:bg-indigo-600 text-white text-sm font-medium rounded-lg transition-colors"
      >
        <Plus class="w-4 h-4" />
        新上传
      </button>
    </div>
  </div>
</template>
