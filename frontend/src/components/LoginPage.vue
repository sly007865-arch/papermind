<script setup>
import { ref } from 'vue'
import { Home, User, Key, Eye, EyeOff } from 'lucide-vue-next'
import { apiUrl, withNgrokHeaders } from '../api.js'

const emit = defineEmits(['admin-login', 'guest-login'])

// 模式选择
const mode = ref('select') // 'select' | 'admin' | 'guest'
const adminPassword = ref('')
const guestToken = ref('')
const showPassword = ref(false)
const error = ref('')
const loading = ref(false)

// 初始设置模式（房东首次配置）
const isInitialSetup = ref(false)
const initialPassword = ref('')
const initialConfirmPassword = ref('')
const initialMinimaxKey = ref('')
const initialLlamaKey = ref('')

function selectAdminMode() {
  mode.value = 'admin'
  error.value = ''
}

function selectGuestMode() {
  mode.value = 'guest'
  error.value = ''
}

function goBack() {
  mode.value = 'select'
  error.value = ''
  adminPassword.value = ''
  guestToken.value = ''
}

async function handleAdminLogin() {
  if (!adminPassword.value) {
    error.value = '请输入管理员密码'
    return
  }

  // 如果是初始设置模式
  if (isInitialSetup.value) {
    if (initialPassword.value.length < 4) {
      error.value = '密码至少4位'
      return
    }
    if (initialPassword.value !== initialConfirmPassword.value) {
      error.value = '两次密码不一致'
      return
    }

    loading.value = true
    try {
      const response = await fetch(apiUrl('/api/auth/admin/config'), {
        method: 'POST',
        headers: withNgrokHeaders({ 'Content-Type': 'application/x-www-form-urlencoded' }),
        body: new URLSearchParams({
          password: initialPassword.value,
          minimax_key: initialMinimaxKey.value,
          llama_key: initialLlamaKey.value,
          is_initial_setup: 'true'
        })
      })

      if (!response.ok) {
        const data = await response.json()
        error.value = data.error || '配置失败'
        return
      }

      // 登录成功，保存密码到 localStorage
      localStorage.setItem('papermind-admin-password', initialPassword.value)
      emit('admin-login', { password: initialPassword.value })
    } catch (e) {
      error.value = '连接服务器失败'
    } finally {
      loading.value = false
    }
    return
  }

  // 验证管理员密码
  loading.value = true
  try {
    const response = await fetch(apiUrl('/api/auth/admin/status'), {
      headers: withNgrokHeaders()
    })
    const data = await response.json()

    if (!data.is_configured) {
      // 首次使用，需要配置
      isInitialSetup.value = true
      loading.value = false
      return
    }

    // 验证密码
    const loginResponse = await fetch(apiUrl('/api/auth/admin/login'), {
      method: 'POST',
      headers: withNgrokHeaders({ 'Content-Type': 'application/x-www-form-urlencoded' }),
      body: new URLSearchParams({ password: adminPassword.value })
    })

    if (!loginResponse.ok) {
      const data = await loginResponse.json()
      error.value = data.error || '密码错误'
      return
    }

    // 登录成功
    localStorage.setItem('papermind-admin-password', adminPassword.value)
    emit('admin-login', { password: adminPassword.value })
  } catch (e) {
    error.value = '连接服务器失败'
  } finally {
    loading.value = false
  }
}

async function handleGuestLogin() {
  if (!guestToken.value) {
    error.value = '请输入访问令牌'
    return
  }

  loading.value = true
  try {
    const response = await fetch(apiUrl('/api/auth/guest/verify'), {
      method: 'POST',
      headers: withNgrokHeaders({ 'Content-Type': 'application/x-www-form-urlencoded' }),
      body: new URLSearchParams({ token: guestToken.value.toUpperCase() })
    })

    if (!response.ok) {
      const data = await response.json()
      error.value = data.error || '令牌无效'
      return
    }

    const data = await response.json()
    // 保存令牌到 localStorage
    localStorage.setItem('papermind-guest-token', guestToken.value.toUpperCase())
    localStorage.setItem('papermind-guest-token-info', JSON.stringify({
      name: data.name,
      remaining: data.remaining
    }))
    emit('guest-login', { token: guestToken.value.toUpperCase(), ...data })
  } catch (e) {
    error.value = '连接服务器失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="min-h-screen bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 flex items-center justify-center p-4">
    <div class="bg-white rounded-2xl shadow-2xl w-full max-w-md p-8">

      <!-- Logo 和标题 -->
      <div class="text-center mb-8">
        <div class="w-16 h-16 bg-indigo-500 rounded-2xl flex items-center justify-center mx-auto mb-4">
          <Home class="w-8 h-8 text-white" />
        </div>
        <h1 class="text-2xl font-bold text-gray-800">PaperMind</h1>
        <p class="text-gray-500 mt-1">硕博文献智能阅读系统</p>
      </div>

      <!-- 模式选择 -->
      <div v-if="mode === 'select'" class="space-y-4">
        <h2 class="text-lg font-semibold text-gray-700 text-center mb-6">选择登录方式</h2>

        <button
          @click="selectAdminMode"
          class="w-full p-4 border-2 border-gray-200 rounded-xl hover:border-indigo-500 hover:bg-indigo-50 transition-all flex items-center gap-4 group"
        >
          <div class="w-12 h-12 bg-indigo-100 rounded-xl flex items-center justify-center group-hover:bg-indigo-500 transition-colors">
            <Key class="w-6 h-6 text-indigo-500 group-hover:text-white" />
          </div>
          <div class="text-left">
            <p class="font-semibold text-gray-800">房东模式</p>
            <p class="text-sm text-gray-500">配置 API Key，管理访问令牌</p>
          </div>
        </button>

        <button
          @click="selectGuestMode"
          class="w-full p-4 border-2 border-gray-200 rounded-xl hover:border-purple-500 hover:bg-purple-50 transition-all flex items-center gap-4 group"
        >
          <div class="w-12 h-12 bg-purple-100 rounded-xl flex items-center justify-center group-hover:bg-purple-500 transition-colors">
            <User class="w-6 h-6 text-purple-500 group-hover:text-white" />
          </div>
          <div class="text-left">
            <p class="font-semibold text-gray-800">租客模式</p>
            <p class="text-sm text-gray-500">输入访问令牌即可使用</p>
          </div>
        </button>
      </div>

      <!-- 房东登录 -->
      <div v-else-if="mode === 'admin'">
        <button @click="goBack" class="text-gray-500 hover:text-gray-700 mb-4 flex items-center gap-1">
          ← 返回
        </button>

        <!-- 初始设置 -->
        <div v-if="isInitialSetup">
          <h2 class="text-lg font-semibold text-gray-700 mb-6">首次配置</h2>
          <p class="text-sm text-gray-500 mb-4">请设置管理员密码并配置 API Key</p>

          <div class="space-y-4">
            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">管理员密码</label>
              <div class="relative">
                <input
                  v-model="initialPassword"
                  :type="showPassword ? 'text' : 'password'"
                  class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                  placeholder="设置密码（至少4位）"
                />
                <button
                  @click="showPassword = !showPassword"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                >
                  <EyeOff v-if="showPassword" class="w-5 h-5" />
                  <Eye v-else class="w-5 h-5" />
                </button>
              </div>
            </div>

            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">确认密码</label>
              <input
                v-model="initialConfirmPassword"
                type="password"
                class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                placeholder="确认密码"
              />
            </div>

            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">Minimax API Key</label>
              <input
                v-model="initialMinimaxKey"
                type="text"
                class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                placeholder="输入您的 Minimax API Key"
              />
            </div>

            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">LlamaParse API Key</label>
              <input
                v-model="initialLlamaKey"
                type="text"
                class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                placeholder="输入您的 LlamaParse API Key"
              />
            </div>

            <p v-if="error" class="text-red-500 text-sm">{{ error }}</p>

            <button
              @click="handleAdminLogin"
              :disabled="loading"
              class="w-full py-3 bg-indigo-500 text-white rounded-lg font-medium hover:bg-indigo-600 disabled:opacity-50 transition-colors"
            >
              {{ loading ? '保存中...' : '完成配置' }}
            </button>
          </div>
        </div>

        <!-- 密码登录 -->
        <div v-else>
          <h2 class="text-lg font-semibold text-gray-700 mb-6">房东登录</h2>

          <div class="space-y-4">
            <div>
              <label class="block text-sm font-medium text-gray-700 mb-1">管理员密码</label>
              <div class="relative">
                <input
                  v-model="adminPassword"
                  :type="showPassword ? 'text' : 'password'"
                  class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                  placeholder="输入管理员密码"
                  @keyup.enter="handleAdminLogin"
                />
                <button
                  @click="showPassword = !showPassword"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                >
                  <EyeOff v-if="showPassword" class="w-5 h-5" />
                  <Eye v-else class="w-5 h-5" />
                </button>
              </div>
            </div>

            <p v-if="error" class="text-red-500 text-sm">{{ error }}</p>

            <button
              @click="handleAdminLogin"
              :disabled="loading"
              class="w-full py-3 bg-indigo-500 text-white rounded-lg font-medium hover:bg-indigo-600 disabled:opacity-50 transition-colors"
            >
              {{ loading ? '验证中...' : '登录' }}
            </button>
          </div>
        </div>
      </div>

      <!-- 租客登录 -->
      <div v-else-if="mode === 'guest'">
        <button @click="goBack" class="text-gray-500 hover:text-gray-700 mb-4 flex items-center gap-1">
          ← 返回
        </button>

        <h2 class="text-lg font-semibold text-gray-700 mb-6">租客登录</h2>

        <div class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">访问令牌</label>
            <input
              v-model="guestToken"
              type="text"
              class="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-purple-500 focus:border-purple-500 uppercase"
              placeholder="输入6位访问令牌"
              maxlength="6"
              @keyup.enter="handleGuestLogin"
            />
          </div>

          <p v-if="error" class="text-red-500 text-sm">{{ error }}</p>

          <button
            @click="handleGuestLogin"
            :disabled="loading"
            class="w-full py-3 bg-purple-500 text-white rounded-lg font-medium hover:bg-purple-600 disabled:opacity-50 transition-colors"
          >
            {{ loading ? '验证中...' : '登录' }}
          </button>
        </div>
      </div>

    </div>
  </div>
</template>
