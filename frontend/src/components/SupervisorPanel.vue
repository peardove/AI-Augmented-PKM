<script setup>
import { computed } from 'vue'
import { uiTheme } from '../composables/useLayout'
import { renderMarkdown } from '../composables/useEditor'
import {
  confirmPendingModify,
  enterSupervisor,
  exitSupervisor,
  globalSessionSearchQuery,
  globalSessionSearchResults,
  loadSupervisorActions,
  rejectPendingModify,
  searchGlobalSessions,
  selectSupervisorSession,
  supervisorActions,
  supervisorChatStatus,
  supervisorHandleKeydown,
  supervisorHistoryExpanded,
  supervisorInput,
  supervisorIsStreaming,
  supervisorLogExpanded,
  supervisorMessages,
  supervisorSessionId,
  supervisorSessions,
  supervisorViewActive,
  sendSupervisorMessage,
} from '../composables/useSupervisor'

const pendingModifies = computed(() =>
  (supervisorActions.value || []).filter((a) => a.status === 'pending_confirm'),
)

async function openSupervisor() {
  await enterSupervisor()
  await loadSupervisorActions()
}

function onExit() {
  exitSupervisor()
}
</script>

<template>
  <div v-if="!supervisorViewActive" class="mb-3">
    <button
      class="w-full rounded border px-3 py-2 text-sm font-medium transition"
      :class="
        uiTheme === 'dark'
          ? 'border-amber-700/60 bg-amber-950/40 text-amber-100 hover:bg-amber-900/50'
          : 'border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100'
      "
      @click="openSupervisor"
    >
      进入超管模式
    </button>
    <p class="mt-1 text-[11px]" :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-600'">
      管理全库文件夹与笔记；修改正文需确认后写入（与笔记内对话独立）
    </p>
  </div>
  <div v-else class="flex min-h-0 flex-1 flex-col">
    <div class="mb-2 flex items-center gap-2">
      <button
        type="button"
        class="rounded px-2 py-1 text-xs"
        :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700' : 'border border-zinc-300 bg-white hover:bg-zinc-100'"
        @click="onExit"
      >
        ← 退出超管模式
      </button>
      <span class="text-xs font-medium" :class="uiTheme === 'dark' ? 'text-zinc-300' : 'text-zinc-800'">超管模式</span>
    </div>
    <p class="mb-2 text-[11px]" :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-600'">
      使用自然语言操作知识库；模型会收到完整目录 JSON（含 id）。{{ supervisorChatStatus }}
    </p>

    <div
      class="mb-2 max-h-32 overflow-y-auto rounded border p-2 text-[11px]"
      :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900' : 'border-zinc-200 bg-zinc-50'"
    >
      <div class="mb-1 font-medium">超管会话</div>
      <button
        v-for="s in supervisorSessions"
        :key="s.session_id"
        class="mr-1 mb-1 rounded px-2 py-0.5"
        :class="
          supervisorSessionId === s.session_id
            ? 'bg-indigo-600 text-white'
            : uiTheme === 'dark'
              ? 'bg-zinc-800 text-zinc-200'
              : 'bg-white text-zinc-800'
        "
        @click="selectSupervisorSession(s.session_id)"
      >
        {{ s.session_title || '会话' }} #{{ s.session_id }}
      </button>
    </div>

    <div
      class="min-h-[120px] flex-1 overflow-y-auto rounded border p-2 text-sm"
      :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-950' : 'border-zinc-200 bg-white'"
    >
      <div v-for="(msg, idx) in supervisorMessages" :key="idx" class="mb-2">
        <div class="text-[10px] uppercase opacity-60">{{ msg.role === 'user' ? '你' : 'AI' }}</div>
        <div
          class="chat-markdown prose prose-invert max-w-none text-sm"
          v-html="renderMarkdown(msg.content || '', false)"
        />
      </div>
    </div>

    <div v-if="pendingModifies.length" class="my-2 space-y-2">
      <div
        v-for="p in pendingModifies"
        :key="p.action_id"
        class="rounded border p-2 text-xs"
        :class="uiTheme === 'dark' ? 'border-amber-800 bg-amber-950/30' : 'border-amber-200 bg-amber-50'"
      >
        <div>待确认修改：{{ p.target_name }}（笔记 #{{ p.target_id }}）</div>
        <div class="mt-1 flex gap-2">
          <button
            class="rounded bg-emerald-600 px-2 py-1 text-white hover:bg-emerald-500"
            @click="confirmPendingModify(p.action_id)"
          >
            确认写入
          </button>
          <button
            class="rounded bg-zinc-600 px-2 py-1 text-white hover:bg-zinc-500"
            @click="rejectPendingModify(p.action_id)"
          >
            拒绝
          </button>
        </div>
      </div>
    </div>

    <textarea
      v-model="supervisorInput"
      class="mt-2 min-h-[56px] w-full resize-y rounded border px-2 py-1 text-sm outline-none"
      :class="uiTheme === 'dark' ? 'border-zinc-600 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white'"
      placeholder="输入指令…（Enter 发送，Shift+Enter 换行）"
      @keydown="supervisorHandleKeydown"
    />
    <button
      class="mt-2 w-full rounded bg-indigo-600 py-2 text-sm text-white disabled:opacity-50"
      :disabled="supervisorIsStreaming"
      @click="sendSupervisorMessage"
    >
      {{ supervisorIsStreaming ? '处理中…' : '发送' }}
    </button>

    <div class="mt-3">
      <button
        class="mb-1 w-full rounded px-2 py-1 text-left text-xs"
        :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200' : 'bg-zinc-100 text-zinc-800'"
        @click="supervisorHistoryExpanded = !supervisorHistoryExpanded"
      >
        {{ supervisorHistoryExpanded ? '▼' : '▶' }} 聊天记录搜索（全库）
      </button>
      <div v-if="supervisorHistoryExpanded" class="space-y-2">
        <input
          v-model="globalSessionSearchQuery"
          class="w-full rounded border px-2 py-1 text-xs"
          :class="uiTheme === 'dark' ? 'border-zinc-600 bg-zinc-900' : 'border-zinc-300'"
          placeholder="搜索关键词…"
          @keyup.enter="searchGlobalSessions"
        />
        <button
          class="text-xs text-indigo-400 hover:underline"
          @click="searchGlobalSessions"
        >
          搜索
        </button>
        <ul class="max-h-28 overflow-y-auto text-[11px]">
          <li v-for="s in globalSessionSearchResults" :key="s.session_id" class="truncate opacity-90">
            #{{ s.session_id }} · {{ s.session_title }}
            <span v-if="s.scope === 'supervisor'" class="text-amber-400">[超管]</span>
            · note {{ s.note_id ?? '—' }}
          </li>
        </ul>
      </div>
    </div>

    <div class="mt-2">
      <button
        class="mb-1 w-full rounded px-2 py-1 text-left text-xs"
        :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200' : 'bg-zinc-100 text-zinc-800'"
        @click="supervisorLogExpanded = !supervisorLogExpanded"
      >
        {{ supervisorLogExpanded ? '▼' : '▶' }} 本超管会话操作日志
      </button>
      <ul
        v-if="supervisorLogExpanded"
        class="max-h-32 overflow-y-auto text-[10px] opacity-90"
        :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'"
      >
        <li v-for="a in supervisorActions" :key="a.action_id" class="mb-1">
          {{ a.action_type }} · {{ a.target_name }} · {{ a.status }}
        </li>
      </ul>
    </div>
  </div>
</template>
