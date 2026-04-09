<script setup>
import { ref, watch, onMounted } from 'vue'
import { ChevronDown, ChevronRight } from 'lucide-vue-next'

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
const displayedContent = ref('')
const isTyping = ref(false)

watch(() => props.content, (newContent) => {
  if (newContent) {
    isTyping.value = true
    displayedContent.value = newContent
  }
}, { immediate: true })

watch(() => props.streaming, (streaming) => {
  if (!streaming) {
    isTyping.value = false
  }
})

function toggleExpand() {
  isExpanded.value = !isExpanded.value
}
</script>

<template>
  <div class="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
    <!-- Header -->
    <button
      @click="toggleExpand"
      class="w-full px-5 py-4 flex items-center gap-3 hover:bg-gray-50 transition-colors text-left"
    >
      <component
        :is="isExpanded ? ChevronDown : ChevronRight"
        class="w-4 h-4 text-indigo-500 flex-shrink-0"
      />
      <span class="font-medium text-gray-800">{{ title }}</span>
      <span
        v-if="streaming && isTyping"
        class="ml-auto text-xs text-indigo-400"
      >
        流式输出中...
      </span>
    </button>

    <!-- Content -->
    <div
      v-show="isExpanded"
      class="px-5 pb-5 border-t border-gray-50"
    >
      <div class="pt-4">
        <p
          :class="[
            'text-gray-600 leading-relaxed whitespace-pre-wrap',
            streaming && isTyping ? 'cursor-blink' : ''
          ]"
        >
          {{ displayedContent }}
          <span v-if="streaming && isTyping" class="inline-block w-0.5 h-4 bg-indigo-400 ml-0.5 animate-pulse"></span>
        </p>
        <p
          v-if="!displayedContent && !streaming"
          class="text-gray-400 italic"
        >
          暂无内容
        </p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.cursor-blink {
  position: relative;
}
</style>
