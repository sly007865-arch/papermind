<script setup>
import { ref } from 'vue'
import { Upload, FileText } from 'lucide-vue-next'

const emit = defineEmits(['file-selected'])

const isDragging = ref(false)
const fileInput = ref(null)

function handleDragOver(e) {
  e.preventDefault()
  isDragging.value = true
}

function handleDragLeave(e) {
  e.preventDefault()
  isDragging.value = false
}

function handleDrop(e) {
  e.preventDefault()
  isDragging.value = false
  const files = e.dataTransfer?.files
  if (files && files.length > 0) {
    processFile(files[0])
  }
}

function handleClick() {
  fileInput.value?.click()
}

function handleFileChange(e) {
  const files = e.target.files
  if (files && files.length > 0) {
    processFile(files[0])
  }
}

function processFile(file) {
  if (file.type !== 'application/pdf') {
    emit('error', '仅支持 PDF 格式')
    return
  }
  if (file.size > 50 * 1024 * 1024) {
    emit('error', '文件过大，请上传 50MB 以内的 PDF')
    return
  }
  emit('file-selected', file)
}
</script>

<template>
  <div
    :class="[
      'border-2 border-dashed rounded-2xl p-12 transition-all duration-200 cursor-pointer',
      isDragging
        ? 'border-indigo-500 bg-indigo-50'
        : 'border-gray-200 hover:border-indigo-300 hover:bg-gray-50'
    ]"
    @dragover="handleDragOver"
    @dragleave="handleDragLeave"
    @drop="handleDrop"
    @click="handleClick"
  >
    <input
      ref="fileInput"
      type="file"
      accept=".pdf"
      class="hidden"
      @change="handleFileChange"
    />

    <div class="flex flex-col items-center text-center">
      <div
        :class="[
          'w-16 h-16 rounded-full flex items-center justify-center mb-4 transition-colors',
          isDragging ? 'bg-indigo-100' : 'bg-gray-100'
        ]"
      >
        <Upload
          :class="[
            'w-8 h-8',
            isDragging ? 'text-indigo-500' : 'text-gray-400'
          ]"
        />
      </div>

      <h3 class="text-lg font-medium text-gray-700 mb-2">
        拖拽或点击上传 PDF 论文
      </h3>

      <div class="flex items-center gap-2 text-sm text-gray-400">
        <FileText class="w-4 h-4" />
        <span>仅支持 PDF 格式，50MB 以内</span>
      </div>
    </div>
  </div>
</template>
