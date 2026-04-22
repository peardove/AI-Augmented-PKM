<script setup>
import {
  authError,
  authMode,
  authNickname,
  authPassword,
  authUsername,
  submitAuth,
  toggleAuthMode,
} from '../composables/useAuth'
import { authToken } from '../api/http'
import { uiTheme } from '../composables/useLayout'
</script>

<template>
  <div
    v-if="!authToken"
    class="absolute inset-0 z-20 flex items-center justify-center bg-black/70"
  >
    <div
      class="w-[360px] rounded border p-4 shadow-xl"
      :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
    >
      <h3 class="mb-3 text-base font-semibold">
        {{ authMode === 'login' ? '登录' : '注册并登录' }}
      </h3>
      <input
        v-model="authUsername"
        class="mb-2 w-full rounded border p-2 text-sm outline-none"
        :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-950 text-zinc-100 placeholder:text-zinc-500' : 'border-zinc-300 bg-zinc-50 text-zinc-900 placeholder:text-zinc-400'"
        placeholder="用户名（3-32位，英文/数字/下划线）"
      />
      <input
        v-if="authMode === 'register'"
        v-model="authNickname"
        class="mb-2 w-full rounded border p-2 text-sm outline-none"
        :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-950 text-zinc-100 placeholder:text-zinc-500' : 'border-zinc-300 bg-zinc-50 text-zinc-900 placeholder:text-zinc-400'"
        placeholder="昵称（可中文，最多24字，不填默认同用户名）"
      />
      <input
        v-model="authPassword"
        type="password"
        class="mb-3 w-full rounded border p-2 text-sm outline-none"
        :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-950 text-zinc-100 placeholder:text-zinc-500' : 'border-zinc-300 bg-zinc-50 text-zinc-900 placeholder:text-zinc-400'"
        placeholder="密码（8-64位，需含字母和数字）"
      />
      <div class="mb-2 flex gap-2">
        <button
          class="flex-1 rounded bg-indigo-600 px-3 py-2 text-sm text-white hover:bg-indigo-500"
          @click="submitAuth"
        >
          {{ authMode === 'login' ? '登录' : '注册并登录' }}
        </button>
        <button
          class="rounded px-3 py-2 text-sm"
          :class="uiTheme === 'dark' ? 'bg-zinc-700 text-white hover:bg-zinc-600' : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'"
          @click="toggleAuthMode"
        >
          切换{{ authMode === 'login' ? '注册' : '登录' }}
        </button>
      </div>
      <p v-if="authError" class="text-xs text-rose-400">{{ authError }}</p>
    </div>
  </div>
</template>
