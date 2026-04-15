<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'

const apiBase = 'http://127.0.0.1:8001'
const authToken = ref(localStorage.getItem('pkm_token') || '')
const authUser = ref(null)
const authMode = ref('login')
const authUsername = ref('')
const authNickname = ref('')
const authPassword = ref('')
const authStatus = ref('')
const authError = ref('')
const healthText = ref('检测中...')
const dbText = ref('未检测')
const notes = ref([])
const activeNoteId = ref(null)
const titleInput = ref('')
const contentInput = ref('')
const saveText = ref('未保存')
const editorViewMode = ref('split')
const loadingNotes = ref(false)
const chatSessions = ref([])
const activeSessionId = ref(null)
const loadingSessions = ref(false)
const chatInput = ref('')
const chatStatus = ref('待发送')
const isStreaming = ref(false)
const chatListRef = ref(null)
const autoScrollEnabled = ref(true)
const chatMessages = ref(defaultChatMessages())
const leftPaneWidth = ref(288)
const rightPaneWidth = ref(384)
const draggingSide = ref(null)
const DEFAULT_LEFT_PANE = 288
const DEFAULT_RIGHT_PANE = 384
const MIN_LEFT_PANE = 220
const MIN_RIGHT_PANE = 320
const MIN_CENTER_PANE = 420

marked.setOptions({
  gfm: true,
  breaks: true,
})

function renderMarkdown(raw) {
  const source = String(raw || '')
  const unsafeHtml = marked.parse(source)
  return DOMPurify.sanitize(unsafeHtml)
}

function defaultChatMessages() {
  return [
    {
      role: 'assistant',
      content: '你好，我是右侧 AI 助手。现在已切到真实流式模式，发送后会逐字显示回复。',
    },
  ]
}

function authHeaders(extraHeaders = {}) {
  const headers = { ...extraHeaders }
  if (authToken.value) {
    headers.Authorization = `Bearer ${authToken.value}`
  }
  return headers
}

async function apiFetch(path, options = {}) {
  const nextOptions = { ...options }
  nextOptions.headers = authHeaders(options.headers || {})
  const response = await fetch(`${apiBase}${path}`, nextOptions)
  if (response.status === 401) {
    authToken.value = ''
    authUser.value = null
    localStorage.removeItem('pkm_token')
    authStatus.value = '登录已失效，请重新登录'
  }
  return response
}

async function checkHealth() {
  try {
    const res = await apiFetch('/api/health')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json()
    healthText.value = data.ok ? '后端在线' : '后端返回异常'
  } catch (error) {
    healthText.value = `后端不可用：${error.message}`
  }
}

async function loadCurrentUser() {
  if (!authToken.value) {
    return
  }
  try {
    const res = await apiFetch('/api/auth/me')
    if (!res.ok) {
      return
    }
    authUser.value = await res.json()
    const displayName = authUser.value.nickname || authUser.value.username
    authStatus.value = `已登录：${displayName}`
  } catch (error) {
    authStatus.value = `读取登录态失败：${error.message}`
  }
}

async function submitAuth() {
  const username = authUsername.value.trim()
  const nickname = authNickname.value.trim()
  const password = authPassword.value.trim()
  authError.value = ''
  if (!username || !password) {
    authError.value = '请输入用户名和密码'
    return
  }
  const endpoint = authMode.value === 'register' ? '/api/auth/register' : '/api/auth/login'
  try {
    const res = await fetch(`${apiBase}${endpoint}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        username,
        password,
        nickname: authMode.value === 'register' ? nickname : '',
      }),
    })
    let data = {}
    try {
      data = await res.json()
    } catch {
      data = {}
    }
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    authToken.value = data.token
    authUser.value = data.user
    localStorage.setItem('pkm_token', data.token)
    authPassword.value = ''
    authNickname.value = ''
    authStatus.value = authMode.value === 'register' ? '注册并登录成功' : '登录成功'
    await loadNotes()
  } catch (error) {
    authError.value = `认证失败：${error.message}`
  }
}

function logout() {
  authToken.value = ''
  authUser.value = null
  notes.value = []
  activeNoteId.value = null
  titleInput.value = ''
  contentInput.value = ''
  chatSessions.value = []
  activeSessionId.value = null
  chatMessages.value = defaultChatMessages()
  localStorage.removeItem('pkm_token')
  authStatus.value = '已退出登录'
  authError.value = ''
}

async function changePassword() {
  if (!authUser.value) {
    return
  }
  const oldPassword = window.prompt('请输入旧密码')
  if (oldPassword === null) {
    return
  }
  const newPassword = window.prompt('请输入新密码（8-64位，需含字母和数字）')
  if (newPassword === null) {
    return
  }
  try {
    const res = await apiFetch('/api/auth/change-password', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        old_password: oldPassword,
        new_password: newPassword,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    authStatus.value = '密码修改成功'
  } catch (error) {
    authError.value = `改密失败：${error.message}`
  }
}

function toggleAuthMode() {
  authMode.value = authMode.value === 'login' ? 'register' : 'login'
  authError.value = ''
}

async function checkDb() {
  dbText.value = '检测中...'
  try {
    const res = await apiFetch('/api/db/ping')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json()
    dbText.value = data.ok ? '数据库连接正常' : '数据库返回异常'
  } catch (error) {
    dbText.value = `数据库不可用：${error.message}`
  }
}

async function loadNotes() {
  loadingNotes.value = true
  try {
    const res = await apiFetch('/api/notes')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    notes.value = await res.json()
    if (notes.value.length > 0 && !activeNoteId.value) {
      await openNote(notes.value[0].note_id)
    }
  } catch (error) {
    console.error(error)
  } finally {
    loadingNotes.value = false
  }
}

async function openNote(noteId) {
  try {
    const res = await apiFetch(`/api/notes/${noteId}`)
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const note = await res.json()
    activeNoteId.value = note.note_id
    titleInput.value = note.title
    contentInput.value = note.content_md
    saveText.value = '已加载'
    await loadChatSessions(note.note_id)
  } catch (error) {
    saveText.value = `加载失败：${error.message}`
  }
}

async function createNote() {
  try {
    const res = await apiFetch('/api/notes', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        title: '未命名笔记',
        content_md: '',
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const note = await res.json()
    await loadNotes()
    await openNote(note.note_id)
  } catch (error) {
    saveText.value = `新建失败：${error.message}`
  }
}

async function saveCurrentNote() {
  if (!activeNoteId.value) {
    saveText.value = '请先新建或选择一篇笔记'
    return
  }

  saveText.value = '保存中...'
  try {
    const res = await apiFetch(`/api/notes/${activeNoteId.value}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        title: titleInput.value,
        content_md: contentInput.value,
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    saveText.value = '保存成功'
    await loadNotes()
  } catch (error) {
    saveText.value = `保存失败：${error.message}`
  }
}

async function deleteCurrentNote() {
  if (!activeNoteId.value) {
    saveText.value = '没有可删除的笔记'
    return
  }

  try {
    const res = await apiFetch(`/api/notes/${activeNoteId.value}`, {
      method: 'DELETE',
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    activeNoteId.value = null
    titleInput.value = ''
    contentInput.value = ''
    chatSessions.value = []
    activeSessionId.value = null
    chatMessages.value = defaultChatMessages()
    saveText.value = '删除成功'
    await loadNotes()
  } catch (error) {
    saveText.value = `删除失败：${error.message}`
  }
}

async function loadChatSessions(noteId, preferredSessionId = null) {
  loadingSessions.value = true
  try {
    const res = await apiFetch(`/api/notes/${noteId}/chat-sessions`)
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const sessions = await res.json()
    chatSessions.value = Array.isArray(sessions) ? sessions : []

    if (chatSessions.value.length === 0) {
      await createChatSession(noteId)
      return
    }

    const targetSessionId =
      preferredSessionId && chatSessions.value.some((item) => item.session_id === preferredSessionId)
        ? preferredSessionId
        : chatSessions.value[0].session_id
    await openChatSession(targetSessionId)
  } catch (error) {
    chatSessions.value = []
    activeSessionId.value = null
    chatMessages.value = defaultChatMessages()
    chatStatus.value = `会话列表读取失败：${error.message}`
  } finally {
    loadingSessions.value = false
  }
}

async function createChatSession(noteId = activeNoteId.value) {
  if (!noteId) {
    return
  }
  try {
    const res = await apiFetch(`/api/notes/${noteId}/chat-sessions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_title: `会话 ${chatSessions.value.length + 1}`,
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const created = await res.json()
    await loadChatSessions(noteId, created.session_id)
  } catch (error) {
    chatStatus.value = `新建会话失败：${error.message}`
  }
}

async function renameActiveChatSession() {
  if (!activeSessionId.value) {
    return
  }
  const current = chatSessions.value.find((item) => item.session_id === activeSessionId.value)
  const nextTitle = window.prompt('请输入新的会话名称', current?.session_title || '')
  if (nextTitle === null) {
    return
  }

  try {
    const res = await apiFetch(`/api/chat-sessions/${activeSessionId.value}`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_title: nextTitle,
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    await loadChatSessions(activeNoteId.value, activeSessionId.value)
    chatStatus.value = '会话已重命名'
  } catch (error) {
    chatStatus.value = `会话重命名失败：${error.message}`
  }
}

async function deleteActiveChatSession() {
  if (!activeSessionId.value || !activeNoteId.value) {
    return
  }
  const ok = window.confirm('确定删除当前会话吗？该会话全部消息会被删除。')
  if (!ok) {
    return
  }

  try {
    const res = await apiFetch(`/api/chat-sessions/${activeSessionId.value}`, {
      method: 'DELETE',
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    await loadChatSessions(activeNoteId.value)
    chatStatus.value = '会话已删除'
  } catch (error) {
    chatStatus.value = `会话删除失败：${error.message}`
  }
}

async function openChatSession(sessionId) {
  try {
    const res = await apiFetch(`/api/chat-sessions/${sessionId}/messages`)
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json()
    activeSessionId.value = sessionId
    if (Array.isArray(data.messages) && data.messages.length > 0) {
      chatMessages.value = data.messages
    } else {
      chatMessages.value = defaultChatMessages()
    }
    chatStatus.value = '会话已加载'
    await scrollChatToBottom()
  } catch (error) {
    activeSessionId.value = null
    chatMessages.value = defaultChatMessages()
    chatStatus.value = `会话读取失败：${error.message}`
  }
}

async function persistSessionMessages() {
  if (!activeSessionId.value) {
    return
  }
  try {
    await apiFetch(`/api/chat-sessions/${activeSessionId.value}/messages`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        messages: chatMessages.value.map((msg) => ({
          role: msg.role,
          content: msg.content,
        })),
      }),
    })
  } catch (error) {
    console.error('会话消息保存失败', error)
  }
}

function currentSessionNeedsAutoTitle() {
  const current = chatSessions.value.find((item) => item.session_id === activeSessionId.value)
  if (!current) {
    return false
  }
  const title = String(current.session_title || '').trim()
  return title.startsWith('会话') || title === '新会话' || title === '未命名会话'
}

async function maybeAutoTitleSession() {
  if (!activeSessionId.value || !activeNoteId.value) {
    return
  }
  if (!currentSessionNeedsAutoTitle()) {
    return
  }
  const effectiveMessages = chatMessages.value.filter((msg) => msg.role === 'user' || msg.role === 'assistant')
  if (effectiveMessages.length < 2) {
    return
  }

  try {
    const res = await apiFetch(`/api/chat-sessions/${activeSessionId.value}/auto-title`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        messages: effectiveMessages,
      }),
    })
    if (!res.ok) {
      return
    }
    const data = await res.json()
    if (!data.skipped) {
      await loadChatSessions(activeNoteId.value, activeSessionId.value)
    }
  } catch (error) {
    console.error('自动命名失败', error)
  }
}

async function sendMessage() {
  const text = chatInput.value.trim()
  if (!text || isStreaming.value || !activeSessionId.value) {
    return
  }

  chatMessages.value.push({
    role: 'user',
    content: text,
  })

  const assistantMsg = {
    role: 'assistant',
    content: '',
  }
  chatMessages.value.push(assistantMsg)
  isStreaming.value = true
  chatStatus.value = 'AI 回复中...'
  chatInput.value = ''
  await scrollChatToBottom()

  // 这里只把“当前笔记全文 + 聊天消息”发给后端，满足你文档里的上下文约束。
  const noteContext = `标题：${titleInput.value || '未命名笔记'}\n\n正文：\n${contentInput.value || ''}`
  const payload = {
    current_note_content: noteContext,
    messages: chatMessages.value.map((msg) => ({
      role: msg.role,
      content: msg.content,
    })),
  }

  try {
    const response = await apiFetch('/api/agent/chat', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    })

    if (!response.ok || !response.body) {
      throw new Error(`HTTP ${response.status}`)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    let doneReceived = false

    while (true) {
      const { value, done } = await reader.read()
      if (done) {
        break
      }

      buffer += decoder.decode(value, { stream: true })
      const events = buffer.split('\n\n')
      buffer = events.pop() ?? ''

      for (const eventChunk of events) {
        const lines = eventChunk.split('\n')
        for (const line of lines) {
          if (!line.startsWith('data: ')) {
            continue
          }
          const raw = line.slice(6)
          const data = JSON.parse(raw)

          if (data.type === 'token') {
            assistantMsg.content += data.content
            chatMessages.value = [...chatMessages.value]
            await scrollChatToBottom()
          } else if (data.type === 'done') {
            doneReceived = true
            chatStatus.value = '回复完成'
          } else if (data.type === 'error') {
            assistantMsg.content += `\n[错误] ${formatAiError(data.content)}`
            chatMessages.value = [...chatMessages.value]
            chatStatus.value = '回复失败'
            await scrollChatToBottom()
          }
        }
      }
    }

    if (!doneReceived && chatStatus.value !== '回复失败') {
      chatStatus.value = '连接结束（未收到 done）'
    }
  } catch (error) {
    assistantMsg.content += `\n[网络异常] ${formatAiError(error.message)}`
    chatMessages.value = [...chatMessages.value]
    chatStatus.value = '请求失败'
    await scrollChatToBottom()
  } finally {
    isStreaming.value = false
    await persistSessionMessages()
    await maybeAutoTitleSession()
  }
}

function formatAiError(rawMessage) {
  const message = String(rawMessage || '')
  if (message.includes('Insufficient Balance')) {
    return 'DeepSeek 余额不足，请在控制台充值后重试。'
  }
  if (message.includes('401')) {
    return 'API Key 无效或已过期，请检查 backend/.env。'
  }
  if (message.includes('timeout') || message.includes('timed out')) {
    return '请求超时，请稍后再试。'
  }
  return message
}

async function scrollChatToBottom() {
  await nextTick()
  if (!chatListRef.value) {
    return
  }
  if (!autoScrollEnabled.value) {
    return
  }
  chatListRef.value.scrollTo({
    top: chatListRef.value.scrollHeight,
    behavior: 'smooth',
  })
}

function handleChatScroll() {
  if (!chatListRef.value) {
    return
  }
  const el = chatListRef.value
  const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  // 距离底部小于 24px 视为“已经在底部附近”，恢复自动贴底。
  autoScrollEnabled.value = distanceFromBottom < 24
}

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

function viewportWidth() {
  return window.innerWidth || document.documentElement.clientWidth || 1280
}

function beginResize(side, event) {
  event.preventDefault()
  draggingSide.value = side
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleResize)
  window.addEventListener('mouseup', endResize)
}

function handleResize(event) {
  if (!draggingSide.value) {
    return
  }

  const vw = viewportWidth()
  const maxLeftByHalf = Math.floor(vw * 0.5)
  const maxRightByHalf = Math.floor(vw * 0.5)
  const maxLeftByCenter = vw - rightPaneWidth.value - MIN_CENTER_PANE
  const maxRightByCenter = vw - leftPaneWidth.value - MIN_CENTER_PANE
  const maxLeft = Math.max(MIN_LEFT_PANE, Math.min(maxLeftByHalf, maxLeftByCenter))
  const maxRight = Math.max(MIN_RIGHT_PANE, Math.min(maxRightByHalf, maxRightByCenter))

  if (draggingSide.value === 'left') {
    leftPaneWidth.value = clamp(event.clientX, MIN_LEFT_PANE, maxLeft)
    return
  }

  const desiredRight = vw - event.clientX
  rightPaneWidth.value = clamp(desiredRight, MIN_RIGHT_PANE, maxRight)
}

function endResize() {
  draggingSide.value = null
  document.body.style.userSelect = ''
  window.removeEventListener('mousemove', handleResize)
  window.removeEventListener('mouseup', endResize)
}

function resetPaneWidth(side) {
  if (side === 'left') {
    leftPaneWidth.value = DEFAULT_LEFT_PANE
    return
  }
  if (side === 'right') {
    rightPaneWidth.value = DEFAULT_RIGHT_PANE
  }
}

onMounted(() => {
  checkHealth()
  checkDb()
  if (authToken.value) {
    loadCurrentUser()
    loadNotes()
  } else {
    authStatus.value = '请先登录'
  }
})

onBeforeUnmount(() => {
  endResize()
})
</script>

<template>
  <div class="relative h-full w-full bg-zinc-950 text-zinc-100">
    <div class="flex items-center justify-between border-b border-zinc-800 px-4 py-2 text-xs">
      <div class="text-zinc-400">{{ authStatus || '未登录' }}</div>
      <div class="flex items-center gap-2">
        <span v-if="authUser" class="rounded bg-zinc-800 px-2 py-1">用户：{{ authUser.username }}</span>
        <span v-if="authUser?.nickname" class="rounded bg-zinc-800 px-2 py-1">昵称：{{ authUser.nickname }}</span>
        <button
          v-if="authUser"
          class="rounded bg-indigo-700 px-2 py-1 text-white"
          @click="changePassword"
        >
          修改密码
        </button>
        <button
          v-if="authUser"
          class="rounded bg-rose-700 px-2 py-1 text-white"
          @click="logout"
        >
          退出登录
        </button>
      </div>
    </div>
    <div class="flex h-full min-w-0">
      <aside class="shrink-0 overflow-hidden border-r border-zinc-800 p-4" :style="{ width: `${leftPaneWidth}px` }">
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-lg font-semibold">文件目录</h2>
          <button class="rounded bg-emerald-600 px-2 py-1 text-xs" @click="createNote">
            新建
          </button>
        </div>
        <ul class="space-y-2 text-sm text-zinc-300">
          <li
            v-for="note in notes"
            :key="note.note_id"
            class="cursor-pointer rounded p-2 transition"
            :class="
              activeNoteId === note.note_id
                ? 'bg-indigo-600 text-white'
                : 'bg-zinc-900 hover:bg-zinc-800'
            "
            :title="note.title"
            @click="openNote(note.note_id)"
          >
            <span class="block truncate whitespace-nowrap">{{ note.title }}</span>
          </li>
          <li v-if="loadingNotes" class="text-xs text-zinc-500">加载列表中...</li>
          <li v-if="!loadingNotes && notes.length === 0" class="text-xs text-zinc-500">
            暂无笔记，点右上角“新建”
          </li>
        </ul>
      </aside>

      <div
        class="w-1 shrink-0 cursor-col-resize bg-zinc-800/80 transition hover:bg-indigo-500"
        @mousedown="beginResize('left', $event)"
        @dblclick="resetPaneWidth('left')"
      ></div>

      <main class="min-w-0 flex-1 border-r border-zinc-800 p-4">
        <div class="mb-3 flex items-center gap-2">
          <h2 class="text-lg font-semibold">编辑器（Layer 2）</h2>
          <span class="text-xs text-zinc-400">{{ saveText }}</span>
        </div>
        <input
          v-model="titleInput"
          class="mb-3 w-full rounded border border-zinc-700 bg-zinc-900 p-2 text-sm outline-none"
          placeholder="笔记标题"
        />
        <div class="mb-2 flex items-center gap-2 text-xs text-zinc-400">
          <span>显示模式：</span>
          <button
            class="rounded px-2 py-1"
            :class="editorViewMode === 'edit' ? 'bg-indigo-600 text-white' : 'bg-zinc-800 text-zinc-300'"
            @click="editorViewMode = 'edit'"
          >
            编辑
          </button>
          <button
            class="rounded px-2 py-1"
            :class="editorViewMode === 'split' ? 'bg-indigo-600 text-white' : 'bg-zinc-800 text-zinc-300'"
            @click="editorViewMode = 'split'"
          >
            分屏
          </button>
          <button
            class="rounded px-2 py-1"
            :class="editorViewMode === 'preview' ? 'bg-indigo-600 text-white' : 'bg-zinc-800 text-zinc-300'"
            @click="editorViewMode = 'preview'"
          >
            预览
          </button>
        </div>
        <div class="mb-2 text-xs text-zinc-500">
          {{ editorViewMode === 'edit' ? '当前为源码编辑模式：Markdown 语法会显示为原始文本。' : '当前已开启 Markdown 渲染。' }}
        </div>
        <div class="flex h-[72%] min-h-0 flex-col gap-2">
          <textarea
            v-if="editorViewMode !== 'preview'"
            v-model="contentInput"
            class="min-h-[150px] flex-1 resize-none rounded border border-zinc-700 bg-zinc-900 p-3 text-sm outline-none"
            placeholder="这里先用文本框模拟编辑器，下一层再接 Vditor。"
          />
          <div
            v-if="editorViewMode !== 'edit'"
            class="markdown-content min-h-[150px] flex-1 overflow-y-auto rounded border border-zinc-700 bg-zinc-900 p-3 text-sm"
            v-html="renderMarkdown(contentInput)"
          ></div>
        </div>
        <div class="mt-3 flex gap-2">
          <button class="rounded bg-indigo-500 px-4 py-2 text-sm font-medium" @click="saveCurrentNote">
            保存
          </button>
          <button class="rounded bg-rose-600 px-4 py-2 text-sm font-medium" @click="deleteCurrentNote">
            删除
          </button>
        </div>
      </main>

      <div
        class="w-1 shrink-0 cursor-col-resize bg-zinc-800/80 transition hover:bg-indigo-500"
        @mousedown="beginResize('right', $event)"
        @dblclick="resetPaneWidth('right')"
      ></div>

      <section class="min-w-0 shrink-0 p-4" :style="{ width: `${rightPaneWidth}px` }">
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-lg font-semibold">AI 侧边栏（流式已接入）</h2>
          <span class="text-xs text-zinc-400">{{ chatStatus }}</span>
        </div>
        <div class="space-y-3 text-sm">
          <div class="rounded border border-zinc-700 bg-zinc-900 p-3">
            后端状态：{{ healthText }}
          </div>
          <div class="rounded border border-zinc-700 bg-zinc-900 p-3">
            数据库状态：{{ dbText }}
          </div>
          <button
            class="rounded bg-indigo-500 px-4 py-2 font-medium text-white transition hover:bg-indigo-400"
            @click="checkDb"
          >
            检测数据库连接
          </button>
        </div>
        <div class="mt-4 rounded border border-zinc-800 bg-zinc-950 p-3">
          <div class="mb-2 flex items-center justify-between">
            <div class="text-xs text-zinc-400">会话列表（当前笔记）</div>
            <div class="flex items-center gap-1">
              <button
                class="rounded bg-emerald-600 px-2 py-1 text-[11px] text-white"
                :disabled="!activeNoteId"
                @click="createChatSession()"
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
          </div>
          <div class="mb-3 max-h-28 overflow-y-auto rounded border border-zinc-800 bg-zinc-900 p-2">
            <div
              v-for="session in chatSessions"
              :key="session.session_id"
              class="mb-1 cursor-pointer rounded px-2 py-1 text-xs"
              :class="
                activeSessionId === session.session_id
                  ? 'bg-indigo-600 text-white'
                  : 'bg-zinc-800 text-zinc-100 hover:bg-zinc-700'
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

          <div class="mb-2 text-xs text-zinc-400">聊天区域（真实流式回复）</div>
          <div
            ref="chatListRef"
            class="mb-3 h-64 max-h-[50vh] space-y-2 overflow-y-auto rounded border border-zinc-800 bg-zinc-900 p-2"
            @scroll="handleChatScroll"
          >
            <div
              v-for="(msg, idx) in chatMessages"
              :key="idx"
              class="rounded px-2 py-1 text-xs leading-5"
              :class="msg.role === 'user' ? 'bg-indigo-600 text-white' : 'bg-zinc-800 text-zinc-100'"
            >
              <span class="mr-1 font-semibold">{{ msg.role === 'user' ? '你' : 'AI' }}:</span>
              <div class="markdown-content chat-markdown mt-1" v-html="renderMarkdown(msg.content)"></div>
            </div>
          </div>
          <textarea
            v-model="chatInput"
            class="mb-2 h-20 w-full resize-none rounded border border-zinc-700 bg-zinc-900 p-2 text-xs outline-none"
            placeholder="输入你想让 AI 做的事，例如：帮我总结当前笔记"
          />
          <button
            class="w-full rounded bg-indigo-500 px-3 py-2 text-sm font-medium text-white transition hover:bg-indigo-400"
            @click="sendMessage"
            :disabled="isStreaming"
          >
            {{ isStreaming ? '生成中...' : '发送' }}
          </button>
        </div>
      </section>
    </div>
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
  </div>
</template>

<style scoped>
.markdown-content:deep(h1),
.markdown-content:deep(h2),
.markdown-content:deep(h3) {
  margin: 0.5rem 0;
  font-weight: 700;
}

.markdown-content:deep(p) {
  margin: 0.4rem 0;
}

.markdown-content:deep(ul),
.markdown-content:deep(ol) {
  margin: 0.4rem 0;
  padding-left: 1.2rem;
}

.markdown-content:deep(code) {
  border-radius: 0.25rem;
  background: rgb(39 39 42);
  padding: 0.1rem 0.3rem;
}

.markdown-content:deep(pre) {
  overflow-x: auto;
  border-radius: 0.4rem;
  background: rgb(24 24 27);
  padding: 0.6rem;
}

.chat-markdown:deep(p:first-child) {
  margin-top: 0;
}
</style>
