<script setup>
import { uiTheme } from '../composables/useLayout'
import {
  closeSessionModePicker,
  confirmCreateSessionWithMode,
  sessionModeDraftAssistant,
  sessionModeDraftScene,
  sessionModePickerVisible,
} from '../composables/useChat'
</script>

<template>
  <div
    v-if="sessionModePickerVisible"
    class="absolute inset-0 z-40 flex items-center justify-center bg-black/70 p-4"
  >
    <div
      class="w-full max-w-md rounded-xl border p-4 shadow-xl"
      :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
    >
      <div class="mb-1 text-sm font-semibold">新建会话：先选择模式</div>
      <div class="mb-3 text-xs" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'">
        该会话创建后模式将锁定，不支持在会话内热切换。
      </div>

      <div class="mb-3">
        <div class="mb-2 text-xs" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-700'">功能模式</div>
        <div class="flex flex-wrap items-center gap-2">
          <button
            class="rounded-full px-3 py-1 text-[11px]"
            :class="
              sessionModeDraftAssistant === 'dialogue'
                ? 'bg-indigo-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-900'
            "
            @click="sessionModeDraftAssistant = 'dialogue'"
          >
            对话模式
          </button>
          <button
            class="rounded-full px-3 py-1 text-[11px]"
            :class="
              sessionModeDraftAssistant === 'assist'
                ? 'bg-indigo-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-900'
            "
            @click="sessionModeDraftAssistant = 'assist'"
          >
            智能伴写
          </button>
        </div>
      </div>

      <div class="mb-3">
        <div class="mb-2 text-xs" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-700'">应用场景</div>
        <div class="flex items-center gap-2">
          <button
            class="rounded-full px-3 py-1 text-[11px]"
            :class="
              sessionModeDraftScene === 'study'
                ? 'bg-emerald-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-900'
            "
            @click="sessionModeDraftScene = 'study'"
          >
            学习场景
          </button>
          <button
            class="rounded-full px-3 py-1 text-[11px]"
            :class="
              sessionModeDraftScene === 'diary'
                ? 'bg-emerald-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-900'
            "
            @click="sessionModeDraftScene = 'diary'"
          >
            日记场景
          </button>
        </div>
      </div>

      <div class="flex justify-end gap-2">
        <button
          class="rounded px-3 py-1 text-xs text-white"
          :class="uiTheme === 'dark' ? 'bg-zinc-700 hover:bg-zinc-600' : 'bg-zinc-500 hover:bg-zinc-600'"
          @click="closeSessionModePicker"
        >
          取消
        </button>
        <button class="rounded bg-indigo-600 px-3 py-1 text-xs text-white hover:bg-indigo-500" @click="confirmCreateSessionWithMode">
          创建会话
        </button>
      </div>
    </div>
  </div>
</template>
