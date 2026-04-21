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
</script>

<template>
  <div
    v-if="!authToken"
    class="absolute inset-0 z-20 flex items-center justify-center bg-black/70"
  >
    <div class="w-[360px] rounded border border-zinc-700 bg-zinc-900 p-4 shadow-xl">
      <h3 class="mb-3 text-base font-semibold">
        {{ authMode === 'login' ? '登录' : '注册并登录' }}
      </h3>
      <input
        v-model="authUsername"
        class="mb-2 w-full rounded border border-zinc-700 bg-zinc-950 p-2 text-sm outline-none"
        placeholder="用户名（3-32位，英文/数字/下划线）"
      />
      <input
        v-if="authMode === 'register'"
        v-model="authNickname"
        class="mb-2 w-full rounded border border-zinc-700 bg-zinc-950 p-2 text-sm outline-none"
        placeholder="昵称（可中文，最多24字，不填默认同用户名）"
      />
      <input
        v-model="authPassword"
        type="password"
        class="mb-3 w-full rounded border border-zinc-700 bg-zinc-950 p-2 text-sm outline-none"
        placeholder="密码（8-64位，需含字母和数字）"
      />
      <div class="mb-2 flex gap-2">
        <button
          class="flex-1 rounded bg-indigo-600 px-3 py-2 text-sm text-white"
          @click="submitAuth"
        >
          {{ authMode === 'login' ? '登录' : '注册并登录' }}
        </button>
        <button
          class="rounded bg-zinc-700 px-3 py-2 text-sm text-white"
          @click="toggleAuthMode"
        >
          切换{{ authMode === 'login' ? '注册' : '登录' }}
        </button>
      </div>
      <p v-if="authError" class="text-xs text-rose-400">{{ authError }}</p>
    </div>
  </div>
</template>
