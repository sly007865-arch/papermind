<script setup>
import { ref, onMounted } from 'vue'
import { Plus, Edit2, Trash2, RefreshCw, ChevronRight, Clock } from 'lucide-vue-next'
import { withNgrokHeaders } from '../api.js'

const emit = defineEmits(['close'])

const loading = ref(false)
const tokens = ref([])
const logs = ref({}) // token_id -> logs
const editingToken = ref(null)

// 表单状态
const showModal = ref(false)
const modalMode = ref('create') // 'create' | 'edit'
const formName = ref('')
const formMaxUses = ref(3)

// 获取 admin password
const adminPassword = localStorage.getItem('papermind-admin-password') || ''

const headers = withNgrokHeaders({
  'X-Admin-Password': adminPassword
})

async function loadTokens() {
  loading.value = true
  try {
    const response = await fetch('/api/admin/tokens', { headers })
    const data = await response.json()
    if (data.tokens) {
      tokens.value = data.tokens
    }
  } catch (e) {
    console.error('Failed to load tokens:', e)
  } finally {
    loading.value = false
  }
}

async function loadLogs(tokenId) {
  if (logs.value[tokenId]) return // 已加载

  try {
    const response = await fetch(`/api/admin/tokens/${tokenId}/logs`, { headers })
    const data = await response.json()
    logs.value[tokenId] = data.logs || []
  } catch (e) {
    console.error('Failed to load logs:', e)
  }
}

function openCreateModal() {
  modalMode.value = 'create'
  formName.value = ''
  formMaxUses.value = 3
  showModal.value = true
}

function openEditModal(token) {
  modalMode.value = 'edit'
  editingToken.value = token
  formName.value = token.name
  formMaxUses.value = token.max_uses
  showModal.value = true
}

async function handleSubmit() {
  if (!formName.value.trim()) {
    alert('请输入令牌名称')
    return
  }

  try {
    if (modalMode.value === 'create') {
      const response = await fetch('/api/admin/tokens', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          ...headers
        },
        body: new URLSearchParams({
          name: formName.value,
          max_uses: formMaxUses.value.toString()
        })
      })
      const data = await response.json()
      if (data.token) {
        // 显示创建的令牌
        alert(`令牌创建成功！\n\n令牌代码：${data.token.token}\n请将此代码分享给朋友`)
      }
    } else {
      await fetch(`/api/admin/tokens/${editingToken.value.id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          ...headers
        },
        body: new URLSearchParams({
          name: formName.value,
          max_uses: formMaxUses.value.toString()
        })
      })
    }
    showModal.value = false
    await loadTokens()
  } catch (e) {
    console.error('Failed to save token:', e)
    alert('保存失败')
  }
}

async function handleDelete(token) {
  if (!confirm(`确定要删除令牌 "${token.name}" 吗？`)) return

  try {
    await fetch(`/api/admin/tokens/${token.id}`, {
      method: 'DELETE',
      headers
    })
    await loadTokens()
  } catch (e) {
    console.error('Failed to delete token:', e)
    alert('删除失败')
  }
}

async function toggleActive(token) {
  try {
    await fetch(`/api/admin/tokens/${token.id}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        ...headers
      },
      body: new URLSearchParams({
        is_active: (!token.is_active).toString()
      })
    })
    await loadTokens()
  } catch (e) {
    console.error('Failed to toggle token:', e)
  }
}

function formatDate(dateStr) {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString('zh-CN')
}

function copyToken(token) {
  navigator.clipboard.writeText(token)
  alert('令牌已复制到剪贴板')
}

onMounted(() => {
  loadTokens()
})
</script>

<template>
  <div class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" @click.self="emit('close')">
    <div class="bg-white rounded-xl shadow-2xl w-full max-w-3xl max-h-[80vh] flex flex-col">
      <!-- Header -->
      <div class="flex items-center justify-between p-4 border-b">
        <h2 class="text-lg font-semibold text-gray-800">房东控制台 - 令牌管理</h2>
        <button @click="emit('close')" class="text-gray-400 hover:text-gray-600">
          ✕
        </button>
      </div>

      <!-- Toolbar -->
      <div class="flex items-center justify-between p-4 border-b">
        <p class="text-sm text-gray-500">管理访问令牌，设置使用限额</p>
        <button
          @click="openCreateModal"
          class="flex items-center gap-2 px-4 py-2 bg-indigo-500 text-white rounded-lg hover:bg-indigo-600 transition-colors"
        >
          <Plus class="w-4 h-4" />
          生成令牌
        </button>
      </div>

      <!-- Token List -->
      <div class="flex-1 overflow-y-auto p-4">
        <div v-if="loading" class="text-center py-8 text-gray-400">加载中...</div>

        <div v-else-if="tokens.length === 0" class="text-center py-8 text-gray-400">
          暂无令牌，点击"生成令牌"创建
        </div>

        <div v-else class="space-y-3">
          <div
            v-for="token in tokens"
            :key="token.id"
            class="border border-gray-200 rounded-lg p-4 hover:border-indigo-300 transition-colors"
          >
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-3">
                <div>
                  <p class="font-medium text-gray-800">{{ token.name }}</p>
                  <div class="flex items-center gap-2 mt-1">
                    <span
                      class="text-xs font-mono px-2 py-0.5 bg-gray-100 rounded cursor-pointer hover:bg-gray-200"
                      @click="copyToken(token.token)"
                      title="点击复制"
                    >
                      {{ token.token }}
                    </span>
                    <span
                      :class="[
                        'text-xs px-2 py-0.5 rounded',
                        token.is_active ? 'bg-green-100 text-green-600' : 'bg-gray-100 text-gray-500'
                      ]"
                    >
                      {{ token.is_active ? '启用' : '禁用' }}
                    </span>
                  </div>
                </div>
              </div>

              <div class="flex items-center gap-4">
                <!-- 额度 -->
                <div class="text-right">
                  <p class="text-sm text-gray-500">剩余额度</p>
                  <p class="text-lg font-bold" :class="token.remaining > 0 ? 'text-green-600' : 'text-red-500'">
                    {{ token.remaining }} / {{ token.max_uses }}
                  </p>
                </div>

                <!-- 操作按钮 -->
                <div class="flex items-center gap-2">
                  <button
                    @click="openEditModal(token)"
                    class="p-2 text-gray-400 hover:text-indigo-500 transition-colors"
                    title="编辑"
                  >
                    <Edit2 class="w-4 h-4" />
                  </button>
                  <button
                    @click="toggleActive(token)"
                    class="p-2 text-gray-400 hover:text-yellow-500 transition-colors"
                    :title="token.is_active ? '禁用' : '启用'"
                  >
                    {{ token.is_active ? '禁用' : '启用' }}
                  </button>
                  <button
                    @click="handleDelete(token)"
                    class="p-2 text-gray-400 hover:text-red-500 transition-colors"
                    title="删除"
                  >
                    <Trash2 class="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>

            <!-- 使用记录 -->
            <div class="mt-3 pt-3 border-t border-gray-100">
              <button
                @click="loadLogs(token.id)"
                class="flex items-center gap-1 text-sm text-gray-500 hover:text-gray-700"
              >
                <Clock class="w-4 h-4" />
                查看使用记录
                <ChevronRight class="w-4 h-4" />
              </button>

              <div v-if="logs[token.id]?.length > 0" class="mt-2 space-y-1">
                <p v-for="(log, idx) in logs[token.id].slice(0, 5)" :key="idx" class="text-xs text-gray-400">
                  {{ formatDate(log.created_at) }} - {{ log.action }} - {{ log.file_name || '-' }}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Modal -->
    <div v-if="showModal" class="fixed inset-0 bg-black/50 flex items-center justify-center z-[60]">
      <div class="bg-white rounded-xl p-6 w-full max-w-sm">
        <h3 class="text-lg font-semibold mb-4">
          {{ modalMode === 'create' ? '生成新令牌' : '编辑令牌' }}
        </h3>

        <div class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">令牌名称</label>
            <input
              v-model="formName"
              type="text"
              class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              placeholder="例如：朋友A的令牌"
            />
          </div>

          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">最大使用次数</label>
            <input
              v-model="formMaxUses"
              type="number"
              min="1"
              max="100"
              class="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
            />
          </div>
        </div>

        <div class="flex gap-3 mt-6">
          <button
            @click="showModal = false"
            class="flex-1 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors"
          >
            取消
          </button>
          <button
            @click="handleSubmit"
            class="flex-1 py-2 bg-indigo-500 text-white rounded-lg hover:bg-indigo-600 transition-colors"
          >
            {{ modalMode === 'create' ? '创建' : '保存' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
