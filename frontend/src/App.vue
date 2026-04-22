<script setup>
import { nextTick, onBeforeUnmount, onMounted, watch } from 'vue'
import 'vditor/dist/index.css'

import AuthModal from './components/AuthModal.vue'
import ChatPanel from './components/ChatPanel.vue'
import Editor from './components/Editor.vue'
import GraphModal from './components/GraphModal.vue'
import SessionModeModal from './components/SessionModeModal.vue'
import Sidebar from './components/Sidebar.vue'

import { authToken } from './api/http'
import {
  authStatus,
  authUser,
  changeNickname,
  changePassword,
  checkDb,
  checkHealth,
  currentAvatarText,
  currentDisplayName,
  loadCurrentUser,
  logout,
  registerPostLoginHook,
  registerPostLogoutHook,
  toggleUserMenu,
  userMenuOpen,
} from './composables/useAuth'
import {
  closeFolderContextMenu,
  folders,
  folderStatus,
  loadFolders,
  registerPostFolderDeleteHook,
} from './composables/useFolders'
import {
  activeNoteId,
  cancelNoteSearchTimer,
  contentInput,
  loadNotes,
  noteFolderId,
  notes,
  registerPostNoteDeleteHook,
  registerPostNoteOpenHook,
  saveText,
  titleInput,
} from './composables/useNotes'
import {
  applyThemeToDocument,
  beginResize,
  draggingSide,
  endResize,
  leftPaneCollapsed,
  leftPaneWidth,
  resetPaneWidth,
  rightPaneCollapsed,
  rightPaneWidth,
  toggleLeftPane,
  toggleRightPane,
  toggleTheme,
  uiTheme,
} from './composables/useLayout'
import {
  autoResizeEditorTextarea,
  destroyVditorEditor,
  ensureVditorEditor,
  refreshEditorPreview,
} from './composables/useEditor'
import {
  activeSessionId,
  chatMessages,
  chatSessions,
  clearContextFiles,
  defaultChatMessages,
  loadChatSessions,
} from './composables/useChat'
import { disposeGraphChart } from './composables/useGraph'

registerPostLoginHook(async () => {
  await loadFolders()
  await loadNotes()
})

registerPostLogoutHook(() => {
  folders.value = []
  notes.value = []
  activeNoteId.value = null
  noteFolderId.value = null
  titleInput.value = ''
  contentInput.value = ''
  chatSessions.value = []
  activeSessionId.value = null
  chatMessages.value = defaultChatMessages()
  clearContextFiles()
  try {
    localStorage.removeItem('pkm_active_note_id')
  } catch {}
})

watch(folderStatus, (value) => {
  if (value) {
    saveText.value = value
  }
})

registerPostFolderDeleteHook(async (folder) => {
  if (Number(noteFolderId.value || 0) === Number(folder.folder_id)) {
    noteFolderId.value = null
  }
  await loadNotes()
})

registerPostNoteOpenHook(async (note) => {
  await nextTick()
  autoResizeEditorTextarea()
  await loadChatSessions(note.note_id)
})

registerPostNoteDeleteHook(() => {
  chatSessions.value = []
  activeSessionId.value = null
  chatMessages.value = defaultChatMessages()
})

onMounted(() => {
  applyThemeToDocument()
  window.addEventListener('click', closeFolderContextMenu)
  checkHealth()
  checkDb()
  if (authToken.value) {
    loadCurrentUser()
    loadFolders()
    loadNotes()
  } else {
    authStatus.value = '请先登录'
  }
  nextTick(() => autoResizeEditorTextarea())
  nextTick(() => ensureVditorEditor())
  nextTick(() => refreshEditorPreview())
})

onBeforeUnmount(() => {
  window.removeEventListener('click', closeFolderContextMenu)
  endResize()
  cancelNoteSearchTimer()
  destroyVditorEditor()
  disposeGraphChart()
})
</script>

<template>
  <div
    class="relative flex h-full w-full flex-col"
    :class="uiTheme === 'dark' ? 'theme-dark bg-zinc-950 text-zinc-100' : 'theme-light bg-zinc-100 text-zinc-900'"
  >
    <div
      class="sticky top-0 z-20 flex shrink-0 items-center justify-between border-b px-4 py-2 text-xs"
      :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950' : 'border-zinc-300 bg-zinc-100'"
    >
      <div class="flex flex-col gap-1">
        <div :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'">{{ authStatus || '未登录' }}</div>
        <button
          class="w-fit rounded px-2 py-1 text-[11px]"
          :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700' : 'border border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-100'"
          @click="toggleLeftPane"
        >
          {{ leftPaneCollapsed ? '展开' : '收起' }}
        </button>
      </div>
      <div class="flex flex-col items-end gap-1">
        <div class="flex items-center gap-2">
          <button
            class="rounded px-2 py-1 text-white"
            :class="uiTheme === 'dark' ? 'bg-zinc-700 hover:bg-zinc-600' : 'bg-amber-500 hover:bg-amber-400'"
            @click="toggleTheme"
          >
            {{ uiTheme === 'dark' ? '亮色模式' : '暗色模式' }}
          </button>
          <div v-if="authUser" class="relative">
            <button
              class="flex items-center gap-2 rounded border px-2 py-1"
              :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
              @click="toggleUserMenu"
            >
              <span
                class="flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-semibold"
                :class="uiTheme === 'dark' ? 'bg-indigo-700 text-white' : 'bg-indigo-500 text-white'"
              >
                {{ currentAvatarText() }}
              </span>
              <span class="max-w-[96px] truncate">{{ currentDisplayName() }}</span>
              <span class="text-[10px]">▼</span>
            </button>
            <div
              v-if="userMenuOpen"
              class="absolute right-0 z-30 mt-2 w-36 rounded border p-1 shadow-lg"
              :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900' : 'border-zinc-300 bg-white'"
            >
              <button
                class="w-full rounded px-2 py-1 text-left text-xs"
                :class="uiTheme === 'dark' ? 'text-zinc-100 hover:bg-zinc-800' : 'text-zinc-900 hover:bg-zinc-100'"
                @click="changeNickname"
              >
                修改昵称
              </button>
              <button
                class="mt-1 w-full rounded px-2 py-1 text-left text-xs"
                :class="uiTheme === 'dark' ? 'text-zinc-100 hover:bg-zinc-800' : 'text-zinc-900 hover:bg-zinc-100'"
                @click="changePassword"
              >
                修改密码
              </button>
              <button
                class="mt-1 w-full rounded px-2 py-1 text-left text-xs"
                :class="uiTheme === 'dark' ? 'text-rose-300 hover:bg-zinc-800' : 'text-rose-700 hover:bg-zinc-100'"
                @click="logout"
              >
                退出登录
              </button>
            </div>
          </div>
        </div>
        <button
          class="rounded px-2 py-1 text-[11px]"
          :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700' : 'border border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-100'"
          @click="toggleRightPane"
        >
          {{ rightPaneCollapsed ? '展开' : '收起' }}
        </button>
      </div>
    </div>
    <div class="flex min-h-0 flex-1 min-w-0 overflow-hidden">
      <aside
        class="relative shrink-0 overflow-y-auto border-r p-4"
        :class="[
          uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900/40' : 'border-zinc-300 bg-zinc-50',
          draggingSide ? '' : 'transition-[width,padding] duration-200',
        ]"
        :style="{ width: leftPaneCollapsed ? '0px' : `${leftPaneWidth}px`, padding: leftPaneCollapsed ? '0px' : undefined, borderRightWidth: leftPaneCollapsed ? '0px' : undefined }"
      >
        <Sidebar v-if="!leftPaneCollapsed" />
      </aside>

      <div
        v-if="!leftPaneCollapsed"
        class="w-1 shrink-0 cursor-col-resize bg-zinc-800/80 transition hover:bg-indigo-500"
        @mousedown="beginResize('left', $event)"
        @dblclick="resetPaneWidth('left')"
      ></div>

      <main
        class="min-w-0 flex-1 overflow-y-auto border-r p-4"
        :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950/40' : 'border-zinc-300 bg-zinc-50/70'"
      >
        <Editor />
      </main>

      <div
        v-if="!rightPaneCollapsed"
        class="w-1 shrink-0 cursor-col-resize bg-zinc-800/80 transition hover:bg-indigo-500"
        @mousedown="beginResize('right', $event)"
        @dblclick="resetPaneWidth('right')"
      ></div>

      <section
        class="min-w-0 shrink-0 overflow-y-auto p-4"
        :class="[
          uiTheme === 'dark' ? 'bg-zinc-950/30 text-zinc-100' : 'bg-zinc-100 text-zinc-900',
          draggingSide ? '' : 'transition-[width,padding] duration-200',
        ]"
        :style="{ width: rightPaneCollapsed ? '0px' : `${rightPaneWidth}px`, padding: rightPaneCollapsed ? '0px' : undefined }"
      >
        <ChatPanel v-if="!rightPaneCollapsed" />
      </section>
    </div>
    <GraphModal />
    <SessionModeModal />
    <AuthModal />
  </div>
</template>

<style>
.markdown-content h1,
.markdown-content h2,
.markdown-content h3 {
  margin: 0.5rem 0;
  font-weight: 700;
}

.markdown-content p {
  margin: 0.4rem 0;
}

.markdown-content ul,
.markdown-content ol {
  margin: 0.4rem 0;
  padding-left: 1.2rem;
}

.markdown-content code {
  border-radius: 0.25rem;
  background: rgb(39 39 42);
  color: rgb(228 228 231);
  padding: 0.1rem 0.3rem;
}

.markdown-content pre {
  overflow-x: auto;
  border-radius: 0.4rem;
  background: rgb(24 24 27);
  color: rgb(228 228 231);
  padding: 0.6rem;
}

.markdown-content pre code {
  background: transparent;
  padding: 0;
  color: inherit;
}

[data-theme="light"] .markdown-content code {
  background: rgb(228 228 231);
  color: rgb(24 24 27);
}

[data-theme="light"] .markdown-content pre {
  background: rgb(244 244 245);
  color: rgb(24 24 27);
  border: 1px solid rgb(228 228 231);
}

.chat-markdown p:first-child {
  margin-top: 0;
}

.thinking-dots {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.thinking-dots span {
  width: 5px;
  height: 5px;
  border-radius: 9999px;
  background: currentColor;
  opacity: 0.35;
  animation: thinking-bounce 1.2s infinite ease-in-out;
}

.thinking-dots span:nth-child(2) {
  animation-delay: 0.15s;
}

.thinking-dots span:nth-child(3) {
  animation-delay: 0.3s;
}

@keyframes thinking-bounce {
  0%,
  80%,
  100% {
    transform: translateY(0);
    opacity: 0.35;
  }
  40% {
    transform: translateY(-2px);
    opacity: 1;
  }
}
</style>
