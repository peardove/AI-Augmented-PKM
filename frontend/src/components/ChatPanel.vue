<script setup>
import { ref } from 'vue'

import { uiTheme } from '../composables/useLayout'
import { checkDb, dbText, healthText } from '../composables/useAuth'
import { activeNoteId } from '../composables/useNotes'
import { renderMarkdown } from '../composables/useEditor'
import {
  activeSessionId,
  canSendMessage,
  chatInput,
  chatListRef,
  chatMessages,
  chatSessions,
  contextFileInputRef,
  contextFiles,
  contextUploadStatus,
  contextUploadTooltip,
  currentSessionModeText,
  deleteActiveChatSession,
  handleChatInputKeydown,
  handleChatScroll,
  handleContextFileChange,
  isStreaming,
  loadingSessions,
  openChatSession,
  openSessionModePicker,
  removeContextFile,
  renameActiveChatSession,
  sendMessage,
  triggerContextFileUpload,
  uploadingContextFile,
} from '../composables/useChat'
import {
  augmentingNote,
  confirmKeepSupplement,
  discardSupplement,
  pendingSupplement,
} from '../composables/useAugment'
import {
  applyGrammarIssue,
  applyTypoIssue,
  grammarIssues,
  ignoreGrammarIssue,
  ignoreTypoIssue,
  locateGrammarIssue,
  locateTypoIssue,
  proofreadStatus,
  proofreading,
  runGrammarProofread,
  runTypoProofread,
  typoIssues,
} from '../composables/useProofread'
import SupervisorPanel from './SupervisorPanel.vue'
import { supervisorViewActive } from '../composables/useSupervisor'

const sessionListExpanded = ref(false)
const aiToolboxExpanded = ref(true)
const proofreadExpanded = ref(false)
</script>

<template>
  <div>
    <div class="mb-4 flex items-center justify-between">
      <h2 class="text-lg font-semibold">AI 侧边栏（流式已接入）</h2>
    </div>
    <SupervisorPanel />
    <template v-if="!supervisorViewActive">
    <div class="space-y-3 text-sm">
      <div
        class="rounded border p-3"
        :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900' : 'border-zinc-300 bg-white text-zinc-900'"
      >
        后端状态：{{ healthText }}
      </div>
      <div
        class="rounded border p-3"
        :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900' : 'border-zinc-300 bg-white text-zinc-900'"
      >
        数据库状态：{{ dbText }}
      </div>
      <button
        class="rounded bg-indigo-500 px-4 py-2 font-medium text-white transition hover:bg-indigo-400"
        @click="checkDb"
      >
        检测数据库连接
      </button>
    </div>
    <div
      class="mt-4 rounded border p-3"
      :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950' : 'border-zinc-300 bg-white'"
    >
      <div class="mb-2 flex items-center justify-between">
        <div class="text-xs" :class="uiTheme === 'dark' ? 'text-zinc-200' : 'text-zinc-900'">会话列表（当前笔记）</div>
        <button
          class="rounded px-2 py-1 text-[11px]"
          :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700' : 'border border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-100'"
          @click="sessionListExpanded = !sessionListExpanded"
        >
          {{ sessionListExpanded ? '收起' : '展开' }}
        </button>
      </div>
      <div v-if="sessionListExpanded">
        <div class="mb-2 flex items-center gap-1">
          <button
            class="rounded bg-emerald-600 px-2 py-1 text-[11px] text-white"
            :disabled="!activeNoteId"
            @click="openSessionModePicker()"
          >
            新会话
          </button>
          <button
            class="rounded bg-zinc-700 px-2 py-1 text-[11px] text-white"
            :disabled="!activeSessionId"
            @click="renameActiveChatSession"
          >
            重命名
          </button>
          <button
            class="rounded bg-rose-700 px-2 py-1 text-[11px] text-white"
            :disabled="!activeSessionId"
            @click="deleteActiveChatSession"
          >
            删除
          </button>
        </div>
        <div
          class="mb-3 max-h-28 overflow-y-auto rounded border p-2"
          :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900' : 'border-zinc-300 bg-white'"
        >
          <div
            v-for="session in chatSessions"
            :key="session.session_id"
            class="mb-1 cursor-pointer rounded px-2 py-1 text-xs"
            :class="
              activeSessionId === session.session_id
                ? 'bg-indigo-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-100 hover:bg-zinc-700'
                  : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'
            "
            @click="openChatSession(session.session_id)"
          >
            {{ session.session_title }}
          </div>
          <div v-if="loadingSessions" class="text-xs text-zinc-500">会话加载中...</div>
          <div v-if="!loadingSessions && chatSessions.length === 0" class="text-xs text-zinc-500">
            暂无会话，点击“新会话”
          </div>
        </div>
      </div>
      <div class="mb-2 flex items-center justify-between">
        <div class="text-xs" :class="uiTheme === 'dark' ? 'text-zinc-200' : 'text-zinc-900'">AI工具箱</div>
        <button
          class="rounded px-2 py-1 text-[11px]"
          :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700' : 'border border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-100'"
          @click="aiToolboxExpanded = !aiToolboxExpanded"
        >
          {{ aiToolboxExpanded ? '收起' : '展开' }}
        </button>
      </div>
      <div
        v-if="aiToolboxExpanded"
        class="mb-2 rounded border p-2 text-xs"
        :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900' : 'border-zinc-300 bg-white text-zinc-900'"
      >
        <button
          class="mb-2 rounded px-2 py-1"
          :class="
            uiTheme === 'dark'
              ? 'bg-zinc-800 text-zinc-100 hover:bg-zinc-700'
              : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'
          "
          @click="proofreadExpanded = !proofreadExpanded"
        >
          {{ proofreadExpanded ? '收起内容校对' : '内容校对' }}
        </button>
        <div v-if="proofreadExpanded" class="space-y-2">
          <div class="flex items-center gap-2">
            <button
              class="rounded-full bg-violet-600 px-3 py-1 text-[11px] text-white disabled:cursor-not-allowed disabled:bg-zinc-700"
              :disabled="proofreading || augmentingNote"
              @click="runTypoProofread"
            >
              {{ proofreading ? '校对中...' : '错别字校对' }}
            </button>
            <button
              class="rounded-full px-3 py-1 text-[11px]"
              :class="uiTheme === 'dark' ? 'bg-zinc-700 text-zinc-300' : 'bg-zinc-500 text-white'"
              :disabled="proofreading || augmentingNote"
              @click="runGrammarProofread"
            >
              {{ proofreading ? '检测中...' : '病句检测' }}
            </button>
          </div>
          <div class="text-[11px]" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-700'">{{ proofreadStatus }}</div>
          <div
            v-if="typoIssues.length > 0"
            class="max-h-44 space-y-2 overflow-y-auto rounded border p-2"
            :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950' : 'border-zinc-300 bg-white'"
          >
            <div
              v-for="issue in typoIssues"
              :key="issue.id"
              class="rounded border p-2"
              :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900' : 'border-zinc-300 bg-zinc-50'"
            >
              <div class="mb-1" :class="uiTheme === 'dark' ? 'text-zinc-200' : 'text-zinc-900'">
                <span :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'">疑似：</span>
                <span class="text-rose-300">{{ issue.wrong }}</span>
                <span class="mx-1" :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-600'">→</span>
                <span class="text-emerald-300">{{ issue.suggestion }}</span>
              </div>
              <div
                v-if="issue.explanation"
                class="mb-2 text-[11px]"
                :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-700'"
              >
                {{ issue.explanation }}
              </div>
              <div class="flex gap-2">
                <button
                  class="rounded px-2 py-1 text-[11px] text-white"
                  :class="uiTheme === 'dark' ? 'bg-zinc-700' : 'bg-zinc-600'"
                  @click="locateTypoIssue(issue)"
                >
                  定位
                </button>
                <button
                  class="rounded px-2 py-1 text-[11px] text-white"
                  :class="uiTheme === 'dark' ? 'bg-zinc-600' : 'bg-zinc-500'"
                  @click="ignoreTypoIssue(issue)"
                >
                  忽略
                </button>
                <button class="rounded bg-emerald-700 px-2 py-1 text-[11px] text-white" @click="applyTypoIssue(issue)">修改</button>
              </div>
            </div>
          </div>
          <div
            v-if="grammarIssues.length > 0"
            class="max-h-44 space-y-2 overflow-y-auto rounded border p-2"
            :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950' : 'border-zinc-300 bg-white'"
          >
            <div
              v-for="issue in grammarIssues"
              :key="issue.id"
              class="rounded border p-2"
              :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900' : 'border-zinc-300 bg-zinc-50'"
            >
              <div class="mb-1" :class="uiTheme === 'dark' ? 'text-zinc-200' : 'text-zinc-900'">
                <span :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'">病句：</span>
                <span class="text-rose-300">{{ issue.original }}</span>
              </div>
              <div class="mb-1" :class="uiTheme === 'dark' ? 'text-zinc-200' : 'text-zinc-900'">
                <span :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'">建议：</span>
                <span class="text-emerald-300">{{ issue.suggestion }}</span>
              </div>
              <div
                v-if="issue.explanation"
                class="mb-2 text-[11px]"
                :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-700'"
              >
                {{ issue.explanation }}
              </div>
              <div class="flex gap-2">
                <button
                  class="rounded px-2 py-1 text-[11px] text-white"
                  :class="uiTheme === 'dark' ? 'bg-zinc-700' : 'bg-zinc-600'"
                  @click="locateGrammarIssue(issue)"
                >
                  定位
                </button>
                <button
                  class="rounded px-2 py-1 text-[11px] text-white"
                  :class="uiTheme === 'dark' ? 'bg-zinc-600' : 'bg-zinc-500'"
                  @click="ignoreGrammarIssue(issue)"
                >
                  忽略
                </button>
                <button class="rounded bg-emerald-700 px-2 py-1 text-[11px] text-white" @click="applyGrammarIssue(issue)">
                  修改
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div
        class="mb-2 rounded border p-2 text-xs"
        :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900' : 'border-zinc-300 bg-white text-zinc-900'"
      >
        <div class="mb-2" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-700'">会话模式（创建时选择）</div>
        <div class="text-[11px]" :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-600'">
          {{ currentSessionModeText() }}
        </div>
      </div>
      <div
        ref="chatListRef"
        class="mb-3 h-[62vh] min-h-[320px] space-y-2 overflow-y-auto rounded border p-2"
        :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900' : 'border-zinc-300 bg-white'"
        @scroll="handleChatScroll"
      >
        <div
          v-for="(msg, idx) in chatMessages"
          :key="idx"
          class="max-w-[88%] rounded-xl px-3 py-2 text-xs leading-5 shadow-sm"
          :class="
            msg.role === 'user'
              ? 'ml-auto bg-indigo-600 text-white'
              : uiTheme === 'dark'
                ? 'mr-auto bg-zinc-800 text-zinc-100'
                : 'mr-auto border border-zinc-300 bg-white text-zinc-900'
          "
        >
          <span class="mr-1 font-semibold">{{ msg.role === 'user' ? '你' : 'AI' }}:</span>
          <div
            v-if="msg.role === 'assistant' && !String(msg.content || '').trim() && isStreaming && idx === chatMessages.length - 1"
            class="mt-1 inline-flex items-center gap-2 text-[12px]"
            :class="uiTheme === 'dark' ? 'text-zinc-300' : 'text-zinc-700'"
          >
            <span>深度思考中</span>
            <span class="thinking-dots">
              <span></span>
              <span></span>
              <span></span>
            </span>
          </div>
          <div v-else class="markdown-content chat-markdown mt-1" v-html="renderMarkdown(msg.content, false)"></div>
        </div>
      </div>
      <div class="relative mb-2">
        <input
          ref="contextFileInputRef"
          type="file"
          class="hidden"
          accept=".txt,.md,.markdown,.docx,.pdf"
          @change="handleContextFileChange"
        />
        <textarea
          v-model="chatInput"
          class="h-24 w-full resize-none rounded border p-2 pr-20 pb-10 text-xs outline-none"
          :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
          placeholder="输入你想让 AI 做的事，例如：帮我总结当前笔记"
          @keydown="handleChatInputKeydown"
        />
        <div class="absolute bottom-2 right-2 flex items-center gap-2">
          <button
            class="relative flex h-7 w-7 items-center justify-center rounded-full border text-sm"
            :class="uiTheme === 'dark' ? 'border-zinc-600 bg-zinc-800 text-zinc-100 hover:bg-zinc-700' : 'border-zinc-300 bg-zinc-100 text-zinc-700 hover:bg-zinc-200'"
            :disabled="uploadingContextFile"
            :title="contextUploadTooltip()"
            @click="triggerContextFileUpload"
          >
            📁
            <span
              v-if="contextFiles.length > 0"
              class="absolute -right-1 -top-1 min-w-[16px] rounded-full bg-cyan-600 px-1 text-[10px] leading-4 text-white"
            >
              {{ contextFiles.length }}
            </span>
          </button>
          <button
            class="flex h-7 w-7 items-center justify-center rounded-full text-sm text-white"
            :class="canSendMessage() ? 'bg-indigo-500 hover:bg-indigo-400' : 'bg-zinc-500/50 cursor-not-allowed'"
            :disabled="!canSendMessage()"
            title="发送（Enter），换行（Shift+Enter）"
            @click="sendMessage"
          >
            ↑
          </button>
        </div>
        <div class="mt-1 text-[11px]" :class="uiTheme === 'dark' ? 'text-zinc-500' : 'text-zinc-600'">
          {{ contextUploadStatus }}
        </div>
      </div>
      <div v-if="contextFiles.length > 0" class="mb-2 max-h-28 space-y-2 overflow-y-auto">
        <div
          v-for="item in contextFiles"
          :key="item.file_id"
          class="relative rounded border px-2 py-2 pl-6 text-[11px]"
          :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900' : 'border-zinc-300 bg-zinc-50'"
        >
          <button
            class="absolute left-1 top-1 h-4 w-4 rounded text-[10px] leading-4 text-white"
            :class="uiTheme === 'dark' ? 'bg-rose-700 hover:bg-rose-600' : 'bg-rose-500 hover:bg-rose-400'"
            @click="removeContextFile(item.file_id)"
            title="移除该文件上下文"
          >
            x
          </button>
          <div class="truncate font-medium" :title="item.filename">{{ item.filename }}</div>
          <div class="opacity-75">
            {{ String(item.file_type || '').toUpperCase() || 'UNKNOWN' }} · {{ item.char_count }} 字
          </div>
        </div>
      </div>
      <div
        v-if="pendingSupplement"
        class="mb-2 rounded border border-indigo-700/60 bg-indigo-950/30 p-2 text-xs text-indigo-100"
      >
        <div class="mb-2">已生成正文补充，是否保留本次修改？</div>
        <div class="flex gap-2">
          <button class="rounded bg-emerald-700 px-2 py-1 text-white" @click="confirmKeepSupplement">保留</button>
          <button class="rounded bg-rose-700 px-2 py-1 text-white" @click="discardSupplement">不保留</button>
        </div>
      </div>
    </div>
    </template>
  </div>
</template>
