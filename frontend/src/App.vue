<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import * as echarts from 'echarts'
import Vditor from 'vditor'
import 'vditor/dist/index.css'

const apiBase = 'http://127.0.0.1:8001'
const authToken = ref(localStorage.getItem('pkm_token') || '')
const uiTheme = ref(localStorage.getItem('pkm_theme') || 'dark')
const authUser = ref(null)
const authMode = ref('login')
const authUsername = ref('')
const authNickname = ref('')
const authPassword = ref('')
const userMenuOpen = ref(false)
const authStatus = ref('')
const authError = ref('')
const healthText = ref('检测中...')
const dbText = ref('未检测')
const folders = ref([])
const expandedFolders = ref({})
const notes = ref([])
const noteSearchKeyword = ref('')
const noteSearchLoading = ref(false)
const noteSearchMatchedIds = ref(new Set())
const noteContentSearchCache = ref({})
const outgoingLinks = ref([])
const incomingLinks = ref([])
const editorTextareaRef = ref(null)
const editorPreviewRef = ref(null)
const vditorEditorRef = ref(null)
const activeNoteId = ref(null)
const noteFolderId = ref(null)
const draggingNoteId = ref(null)
const dragOverFolderId = ref(null)
const dragOverNoteId = ref(null)
const folderContextMenu = ref({
  visible: false,
  x: 0,
  y: 0,
  folderId: null,
  folderName: '',
})
const titleInput = ref('')
const contentInput = ref('')
const saveText = ref('未保存')
const editorViewMode = ref('split')
const loadingNotes = ref(false)
const chatSessions = ref([])
const createdSessionModeOverrides = ref({})
const activeSessionId = ref(null)
const loadingSessions = ref(false)
const chatInput = ref('')
const contextFileInputRef = ref(null)
const uploadingContextFile = ref(false)
const contextUploadStatus = ref('未上传文件')
const contextFiles = ref([])
const chatStatus = ref('待发送')
const isStreaming = ref(false)
const assistantMode = ref('dialogue')
const sceneMode = ref('study')
const sessionModePickerVisible = ref(false)
const sessionModePickerNoteId = ref(null)
const sessionModeDraftAssistant = ref('dialogue')
const sessionModeDraftScene = ref('study')
const proofreadExpanded = ref(false)
const sessionListExpanded = ref(false)
const aiToolboxExpanded = ref(true)
const proofreadStatus = ref('未检测')
const proofreading = ref(false)
const typoIssues = ref([])
const grammarIssues = ref([])
const augmentingNote = ref(false)
const pendingSupplement = ref(null)
const ragRecommending = ref(false)
const ragRecommendText = ref('尚未推荐')
const ragRecommendedNotes = ref([])
const ragLinkConfirmVisible = ref(false)
const graphVisible = ref(false)
const graphLoading = ref(false)
const graphNodes = ref([])
const graphEdges = ref([])
const graphContainerRef = ref(null)
let graphChart = null
let vditorEditor = null
let syncingFromVditor = false
let noteSearchTimer = null
let noteSearchSeq = 0
const chatListRef = ref(null)
const autoScrollEnabled = ref(true)
const chatMessages = ref(defaultChatMessages())
const leftPaneWidth = ref(288)
const rightPaneWidth = ref(384)
const leftPaneCollapsed = ref(false)
const rightPaneCollapsed = ref(false)
const lastLeftPaneWidth = ref(288)
const lastRightPaneWidth = ref(384)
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

function toWikiMarkdown(source) {
  return source.replace(/\[\[([^\[\]\n]+?)\]\]/g, (_, rawTitle) => {
    const title = String(rawTitle || '').trim()
    if (!title) {
      return _
    }
    return `[${title}](note://${encodeURIComponent(title)})`
  })
}

function renderMarkdown(raw, enableWikiLinks = false) {
  const source = String(raw || '')
  const markdown = enableWikiLinks ? toWikiMarkdown(source) : source
  let unsafeHtml = marked.parse(markdown)
  if (enableWikiLinks) {
    unsafeHtml = unsafeHtml.replace(/href="note:\/\/([^"]+)"/g, 'href="#" data-note-link="$1"')
  }
  return DOMPurify.sanitize(unsafeHtml)
}

async function refreshEditorPreview() {
  if (editorViewMode.value === 'edit') {
    return
  }
  await nextTick()
  const el = editorPreviewRef.value
  if (!el) {
    return
  }
  const markdown = toWikiMarkdown(String(contentInput.value || ''))
  await Vditor.preview(el, markdown, {
    mode: uiTheme.value === 'dark' ? 'dark' : 'light',
    markdown: {
      breaks: true,
    },
  })
}

async function ensureVditorEditor() {
  if (editorViewMode.value === 'preview') {
    return
  }
  await nextTick()
  const mountEl = vditorEditorRef.value
  if (!mountEl) {
    return
  }
  if (vditorEditor) {
    return
  }
  vditorEditor = new Vditor(mountEl, {
    mode: 'ir',
    height: '100%',
    theme: uiTheme.value === 'dark' ? 'dark' : 'classic',
    cache: {
      enable: false,
    },
    toolbarConfig: {
      pin: true,
    },
    value: contentInput.value || '',
    after: () => {
      if (!vditorEditor) {
        return
      }
      syncingFromVditor = true
      vditorEditor.setValue(contentInput.value || '')
      syncingFromVditor = false
    },
    input: (value) => {
      if (syncingFromVditor) {
        return
      }
      contentInput.value = value
    },
  })
}

function destroyVditorEditor() {
  if (!vditorEditor) {
    return
  }
  try {
    vditorEditor.destroy()
  } catch {
    // ignore
  }
  vditorEditor = null
}

function applyThemeToDocument() {
  if (typeof document === 'undefined') {
    return
  }
  document.documentElement.setAttribute('data-theme', uiTheme.value)
}

function toggleTheme() {
  uiTheme.value = uiTheme.value === 'dark' ? 'light' : 'dark'
}

function defaultChatMessages() {
  return [
    {
      role: 'assistant',
      content: '你好，我是右侧 AI 助手。现在已切到真实流式模式，发送后会逐字显示回复。',
    },
  ]
}

const AI_SUPPLEMENT_START = '<!-- AI_SUPPLEMENT_START -->'
const AI_SUPPLEMENT_END = '<!-- AI_SUPPLEMENT_END -->'
const RAG_LINK_BLOCK_START = '<!-- RAG_RELATED_LINKS_START -->'
const RAG_LINK_BLOCK_END = '<!-- RAG_RELATED_LINKS_END -->'

function stripExistingAiSupplement(source) {
  const text = String(source || '')
  const pattern = new RegExp(`${AI_SUPPLEMENT_START}[\\s\\S]*?${AI_SUPPLEMENT_END}`, 'g')
  return text.replace(pattern, '').trimEnd()
}

function buildAiSupplementBlock(markdown, sceneModeValue) {
  const sceneLabel = sceneModeValue === 'diary' ? '日记场景' : '学习场景'
  return [
    '---',
    '',
    AI_SUPPLEMENT_START,
    '### 智能伴写小助手为您补充：',
    `> 场景：${sceneLabel}`,
    '',
    String(markdown || '').trim(),
    AI_SUPPLEMENT_END,
  ].join('\n')
}

function clearTypoIssues() {
  typoIssues.value = []
  grammarIssues.value = []
  proofreadStatus.value = '未检测'
}

function clearPendingSupplement() {
  pendingSupplement.value = null
}

function clearRagRecommendResult() {
  ragRecommendedNotes.value = []
  ragRecommendText.value = '尚未推荐'
  ragLinkConfirmVisible.value = false
}

function stripExistingRagLinkBlock(source) {
  const text = String(source || '')
  const pattern = new RegExp(`${RAG_LINK_BLOCK_START}[\\s\\S]*?${RAG_LINK_BLOCK_END}`, 'g')
  return text.replace(pattern, '').trimEnd()
}

function buildRagLinkBlock(relatedNotes) {
  const links = relatedNotes
    .map((item) => String(item?.title || '').trim())
    .filter((title) => !!title)
    .map((title) => `- [[${title}]]`)
  return [
    '---',
    '',
    RAG_LINK_BLOCK_START,
    '### 相关文章关联记录',
    '以下文章经智能检索后与你的当前笔记存在较高语义相关性，已建立双向链接：',
    '',
    ...links,
    RAG_LINK_BLOCK_END,
  ].join('\n')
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
    userMenuOpen.value = false
    authStatus.value = authMode.value === 'register' ? '注册并登录成功' : '登录成功'
    await loadFolders()
    await loadNotes()
  } catch (error) {
    authError.value = `认证失败：${error.message}`
  }
}

function logout() {
  authToken.value = ''
  authUser.value = null
  folders.value = []
  notes.value = []
  activeNoteId.value = null
  noteFolderId.value = null
  titleInput.value = ''
  contentInput.value = ''
  chatSessions.value = []
  activeSessionId.value = null
  chatMessages.value = defaultChatMessages()
  clearPendingSupplement()
  clearRagRecommendResult()
  clearTypoIssues()
  clearContextFiles()
  userMenuOpen.value = false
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
    userMenuOpen.value = false
    authStatus.value = '密码修改成功'
  } catch (error) {
    authError.value = `改密失败：${error.message}`
    authStatus.value = `改密失败：${error.message}`
  }
}

async function changeNickname() {
  if (!authUser.value) {
    return
  }
  const currentName = String(authUser.value.nickname || authUser.value.username || '').trim()
  const nextName = window.prompt('请输入新昵称（最多24字）', currentName)
  if (nextName === null) {
    return
  }
  const nickname = nextName.trim()
  if (!nickname) {
    authError.value = '昵称不能为空'
    return
  }
  try {
    const res = await apiFetch('/api/auth/change-nickname', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        nickname,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    authUser.value = data.user || authUser.value
    userMenuOpen.value = false
    const displayName = authUser.value.nickname || authUser.value.username
    authStatus.value = `昵称已更新：${displayName}`
  } catch (error) {
    authError.value = `改昵称失败：${error.message}`
    authStatus.value = `改昵称失败：${error.message}`
  }
}

function currentDisplayName() {
  if (!authUser.value) {
    return '访客'
  }
  return String(authUser.value.nickname || authUser.value.username || '用户')
}

function currentAvatarText() {
  const name = currentDisplayName().trim()
  if (!name) {
    return 'U'
  }
  return name.slice(0, 1).toUpperCase()
}

function toggleUserMenu() {
  userMenuOpen.value = !userMenuOpen.value
}

function toggleAuthMode() {
  authMode.value = authMode.value === 'login' ? 'register' : 'login'
  authError.value = ''
}

function triggerContextFileUpload() {
  contextFileInputRef.value?.click()
}

function removeContextFile(fileId) {
  contextFiles.value = contextFiles.value.filter((item) => item.file_id !== fileId)
  contextUploadStatus.value = contextFiles.value.length ? '已更新文件上下文' : '已清空文件上下文'
}

function clearContextFiles() {
  contextFiles.value = []
  contextUploadStatus.value = '已清空文件上下文'
}

function buildAdditionalContext() {
  if (!contextFiles.value.length) {
    return ''
  }
  const parts = []
  let total = 0
  for (const item of contextFiles.value) {
    const text = String(item.extracted_text || '').trim()
    if (!text) {
      continue
    }
    const remain = 12000 - total
    if (remain <= 0) {
      break
    }
    const clipped = text.slice(0, Math.min(3200, remain))
    parts.push(`【文件：${item.filename}】\n${clipped}`)
    total += clipped.length
  }
  return parts.join('\n\n---\n\n')
}

function buildWorkspaceOverviewContext() {
  const folderLines = folders.value.map((folder) => {
    const folderNotes = notesInFolder(folder.folder_id, false).map((item) => item.title).slice(0, 12)
    return `- 文件夹「${folder.folder_name}」: ${folderNotes.length ? folderNotes.join('、') : '（空）'}`
  })
  const uncategorized = uncategorizedNotes(false).map((item) => item.title).slice(0, 12)
  const uncategorizedLine = `- 未分类: ${uncategorized.length ? uncategorized.join('、') : '（空）'}`
  return ['当前知识库目录概览：', ...folderLines, uncategorizedLine].join('\n')
}

function canSendMessage() {
  return !!String(chatInput.value || '').trim() && !isStreaming.value && !augmentingNote.value && !!activeSessionId.value
}

function contextUploadTooltip() {
  const count = contextFiles.value.length
  const base = '上传文件（支持 txt/md/docx/pdf）'
  if (!count) {
    return `${base}\n${contextUploadStatus.value || '未上传文件'}`
  }
  const latest = contextFiles.value[0]
  return `${base}\n已载入 ${count} 个文件，最近：${latest?.filename || '未知文件'}`
}

async function handleContextFileChange(event) {
  const file = event?.target?.files?.[0]
  if (!file || uploadingContextFile.value) {
    return
  }
  uploadingContextFile.value = true
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await apiFetch('/api/files/upload', {
      method: 'POST',
      body: formData,
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    const next = {
      file_id: data.file_id,
      filename: data.filename,
      file_type: data.file_type,
      char_count: data.char_count,
      text_preview: data.text_preview,
      extracted_text: data.extracted_text,
    }
    contextFiles.value = [next, ...contextFiles.value].slice(0, 8)
    chatStatus.value = `已载入文件上下文：${data.filename}`
    contextUploadStatus.value = `上传成功：${data.filename}（${data.char_count} 字）`
  } catch (error) {
    chatStatus.value = `文件上传失败：${error.message}`
    contextUploadStatus.value = `上传失败：${error.message}`
  } finally {
    uploadingContextFile.value = false
    if (event?.target) {
      event.target.value = ''
    }
  }
}

function closeFolderContextMenu() {
  folderContextMenu.value.visible = false
}

function openFolderContextMenu(event, folder) {
  folderContextMenu.value = {
    visible: true,
    x: event.clientX,
    y: event.clientY,
    folderId: folder.folder_id,
    folderName: folder.folder_name || '',
  }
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

async function loadFolders() {
  try {
    const res = await apiFetch('/api/folders')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    folders.value = await res.json()
  } catch {
    folders.value = []
  }
}

function noteSearchActive() {
  return !!String(noteSearchKeyword.value || '').trim()
}

function noteMatchesSearch(item) {
  if (!noteSearchActive()) {
    return true
  }
  return noteSearchMatchedIds.value.has(item.note_id)
}

function displayedFolders() {
  if (!noteSearchActive()) {
    return folders.value
  }
  return folders.value.filter((folder) => notesInFolder(folder.folder_id).length > 0)
}

function notesInFolder(folderId, applySearch = true) {
  return notes.value.filter(
    (item) => Number(item.folder_id || 0) === Number(folderId) && (!applySearch || noteMatchesSearch(item))
  )
}

function uncategorizedNotes(applySearch = true) {
  return notes.value.filter((item) => item.folder_id == null && (!applySearch || noteMatchesSearch(item)))
}

function isFolderExpanded(folderId) {
  return expandedFolders.value[folderId] !== false
}

function toggleFolderExpanded(folderId) {
  expandedFolders.value[folderId] = !isFolderExpanded(folderId)
}

function runNoteSearchDebounced() {
  if (noteSearchTimer) {
    clearTimeout(noteSearchTimer)
  }
  noteSearchTimer = setTimeout(() => {
    executeNoteSearch()
  }, 250)
}

async function executeNoteSearch() {
  const keyword = String(noteSearchKeyword.value || '').trim()
  if (!keyword) {
    noteSearchLoading.value = false
    noteSearchMatchedIds.value = new Set()
    return
  }
  noteSearchLoading.value = true
  const seq = ++noteSearchSeq
  const keywordLower = keyword.toLowerCase()
  try {
    let ids = []
    const res = await apiFetch(`/api/notes/search?q=${encodeURIComponent(keyword)}`)
    if (res.ok) {
      const data = await res.json().catch(() => ({}))
      ids = Array.isArray(data.note_ids) ? data.note_ids.map((x) => Number(x)) : []
    }

    // 兜底：后端不可用/未重启/返回为空时，自动降级到前端本地搜索（标题 + 正文缓存）。
    if (!res.ok || ids.length === 0) {
      for (const note of notes.value) {
        if (seq !== noteSearchSeq) {
          return
        }
        const title = String(note.title || '').toLowerCase()
        if (title.includes(keywordLower)) {
          ids.push(Number(note.note_id))
          continue
        }
        const cached = String(noteContentSearchCache.value[note.note_id] || '').toLowerCase()
        if (cached) {
          if (cached.includes(keywordLower)) {
            ids.push(Number(note.note_id))
          }
          continue
        }
        try {
          const noteRes = await apiFetch(`/api/notes/${note.note_id}`)
          if (!noteRes.ok) {
            continue
          }
          const noteData = await noteRes.json().catch(() => ({}))
          const content = String(noteData.content_md || '')
          noteContentSearchCache.value[note.note_id] = content
          if (content.toLowerCase().includes(keywordLower)) {
            ids.push(Number(note.note_id))
          }
        } catch {
          // ignore per-note failure
        }
      }
    }

    // 当前打开且未保存的笔记也纳入结果，避免“明明看得到却搜不到”。
    if (activeNoteId.value) {
      const currentTitle = String(titleInput.value || '').toLowerCase()
      const currentContent = String(contentInput.value || '').toLowerCase()
      if (currentTitle.includes(keywordLower) || currentContent.includes(keywordLower)) {
        ids.push(Number(activeNoteId.value))
      }
    }

    if (seq !== noteSearchSeq) {
      return
    }
    noteSearchMatchedIds.value = new Set(ids)
  } catch {
    if (seq !== noteSearchSeq) {
      return
    }
    noteSearchMatchedIds.value = new Set()
  } finally {
    if (seq === noteSearchSeq) {
      noteSearchLoading.value = false
    }
  }
}

async function createFolder() {
  if (!authUser.value) {
    return
  }
  const rawName = window.prompt('请输入文件夹名称')
  if (rawName === null) {
    return
  }
  const folderName = rawName.trim()
  if (!folderName) {
    return
  }
  try {
    const res = await apiFetch('/api/folders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ folder_name: folderName }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    await loadFolders()
    saveText.value = `已创建文件夹：${data.folder_name || folderName}`
  } catch (error) {
    saveText.value = `创建文件夹失败：${error.message}`
  }
}

async function renameFolder(folder) {
  const rawName = window.prompt('请输入新的文件夹名称', folder.folder_name || '')
  if (rawName === null) {
    return
  }
  const folderName = rawName.trim()
  if (!folderName) {
    return
  }
  try {
    const res = await apiFetch(`/api/folders/${folder.folder_id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ folder_name: folderName }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    await loadFolders()
    saveText.value = `已重命名文件夹：${data.folder_name || folderName}`
  } catch (error) {
    saveText.value = `重命名文件夹失败：${error.message}`
  }
}

async function deleteFolder(folder) {
  const ok = window.confirm(`确认删除文件夹「${folder.folder_name}」吗？文件夹内笔记将转为未分类。`)
  if (!ok) {
    return
  }
  try {
    const res = await apiFetch(`/api/folders/${folder.folder_id}`, { method: 'DELETE' })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    if (Number(noteFolderId.value || 0) === Number(folder.folder_id)) {
      noteFolderId.value = null
    }
    await loadFolders()
    await loadNotes()
    saveText.value = '文件夹删除成功'
  } catch (error) {
    saveText.value = `删除文件夹失败：${error.message}`
  }
}

function handleNoteDragStart(note, event) {
  draggingNoteId.value = note.note_id
  if (event?.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(note.note_id))
  }
}

function handleNoteDragEnd() {
  draggingNoteId.value = null
  dragOverFolderId.value = null
  dragOverNoteId.value = null
}

function markDragOverFolder(folderId) {
  if (!draggingNoteId.value) {
    return
  }
  dragOverFolderId.value = folderId
  dragOverNoteId.value = null
}

function markDragOverNote(folderId, noteId) {
  if (!draggingNoteId.value) {
    return
  }
  dragOverFolderId.value = folderId
  dragOverNoteId.value = noteId
}

async function reorderNoteTo(targetFolderId, beforeNoteId = null) {
  if (!draggingNoteId.value) {
    return
  }
  const movingId = draggingNoteId.value
  draggingNoteId.value = null
  dragOverFolderId.value = null
  dragOverNoteId.value = null
  try {
    const res = await apiFetch('/api/notes/reorder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        note_id: movingId,
        target_folder_id: targetFolderId,
        before_note_id: beforeNoteId,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    await loadNotes()
    if (activeNoteId.value) {
      const activeExists = notes.value.some((item) => item.note_id === activeNoteId.value)
      if (!activeExists) {
        activeNoteId.value = null
      }
    }
  } catch (error) {
    saveText.value = `拖拽排序失败：${error.message}`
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
    const validIds = new Set(notes.value.map((item) => Number(item.note_id)))
    const nextCache = {}
    Object.keys(noteContentSearchCache.value).forEach((key) => {
      const id = Number(key)
      if (validIds.has(id)) {
        nextCache[id] = noteContentSearchCache.value[key]
      }
    })
    noteContentSearchCache.value = nextCache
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
    noteFolderId.value = note.folder_id ?? null
    titleInput.value = note.title
    contentInput.value = note.content_md
    saveText.value = '已加载'
    clearPendingSupplement()
    clearRagRecommendResult()
    clearTypoIssues()
    await nextTick()
    autoResizeEditorTextarea()
    await loadNoteLinks(note.note_id)
    await loadChatSessions(note.note_id)
  } catch (error) {
    saveText.value = `加载失败：${error.message}`
  }
}

async function createNote(targetFolderId = undefined) {
  try {
    const folderId = targetFolderId !== undefined ? targetFolderId : noteFolderId.value
    const res = await apiFetch('/api/notes', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        title: '未命名笔记',
        content_md: '',
        folder_id: folderId || null,
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const note = await res.json()
    clearPendingSupplement()
    clearRagRecommendResult()
    clearTypoIssues()
    await loadNotes()
    await openNote(note.note_id)
    await nextTick()
    autoResizeEditorTextarea()
  } catch (error) {
    saveText.value = `新建失败：${error.message}`
  }
}

async function createNoteInFolderByContext() {
  if (!folderContextMenu.value.folderId) {
    return
  }
  const folderId = folderContextMenu.value.folderId
  closeFolderContextMenu()
  await createNote(folderId)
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
        folder_id: noteFolderId.value || null,
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    saveText.value = '保存成功'
    await loadNoteLinks(activeNoteId.value)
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
    noteFolderId.value = null
    titleInput.value = ''
    contentInput.value = ''
    outgoingLinks.value = []
    incomingLinks.value = []
    chatSessions.value = []
    activeSessionId.value = null
    chatMessages.value = defaultChatMessages()
    clearPendingSupplement()
    clearRagRecommendResult()
    clearTypoIssues()
    saveText.value = '删除成功'
    await loadNotes()
  } catch (error) {
    saveText.value = `删除失败：${error.message}`
  }
}

async function loadNoteLinks(noteId) {
  if (!noteId) {
    outgoingLinks.value = []
    incomingLinks.value = []
    return
  }
  try {
    const res = await apiFetch(`/api/notes/${noteId}/links`)
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json()
    outgoingLinks.value = Array.isArray(data.outgoing) ? data.outgoing : []
    incomingLinks.value = Array.isArray(data.incoming) ? data.incoming : []
  } catch (error) {
    outgoingLinks.value = []
    incomingLinks.value = []
  }
}

async function recommendRelatedNotes() {
  if (!activeNoteId.value) {
    ragRecommendText.value = '请先选择一篇笔记'
    return
  }
  if (!String(contentInput.value || '').trim()) {
    ragRecommendedNotes.value = []
    ragRecommendText.value = '当前笔记内容为空，无法推荐'
    return
  }

  ragRecommending.value = true
  ragRecommendText.value = '正在检索相关文章...'
  try {
    const res = await apiFetch('/api/rag/recommend-related', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        note_id: activeNoteId.value,
        note_title: titleInput.value || '',
        note_content: contentInput.value || '',
        similarity_threshold: 0.75,
        max_results: 3,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    ragRecommendedNotes.value = Array.isArray(data.related_notes) ? data.related_notes : []
    ragRecommendText.value = String(data.message || '检索完成')
    ragLinkConfirmVisible.value = ragRecommendedNotes.value.length > 0
  } catch (error) {
    ragRecommendedNotes.value = []
    ragRecommendText.value = `检索失败：${error.message}`
    ragLinkConfirmVisible.value = false
  } finally {
    ragRecommending.value = false
  }
}

function rejectBuildRagLinks() {
  ragLinkConfirmVisible.value = false
}

async function confirmBuildRagLinks() {
  if (!ragRecommendedNotes.value.length) {
    ragLinkConfirmVisible.value = false
    return
  }

  const cleanContent = stripExistingRagLinkBlock(contentInput.value)
  const block = buildRagLinkBlock(ragRecommendedNotes.value)
  contentInput.value = `${cleanContent}\n\n${block}`.trim()
  ragLinkConfirmVisible.value = false
  saveText.value = '已追加关联区块，正在保存...'
  await nextTick()
  autoResizeEditorTextarea()
  await saveCurrentNote()
}

function disposeGraphChart() {
  if (graphChart) {
    try {
      graphChart.dispose()
    } catch {
      // ignore
    }
    graphChart = null
  }
}

function closeGraph() {
  graphVisible.value = false
  disposeGraphChart()
}

function initGraphChart() {
  if (!graphContainerRef.value) {
    return
  }
  disposeGraphChart()
  graphChart = echarts.init(graphContainerRef.value)

  const nodeData = (graphNodes.value || []).map((n) => ({
    id: String(n.note_id),
    name: n.title,
  }))

  const linkData = (graphEdges.value || []).map((e) => ({
    source: String(e.source_note_id),
    target: String(e.target_note_id),
  }))

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      formatter: (p) => {
        if (p?.dataType === 'node') {
          const title = p?.data?.name || ''
          return `笔记：${title}`
        }
        return ''
      },
    },
    series: [
      {
        type: 'graph',
        layout: 'force',
        roam: true,
        draggable: true,
        symbolSize: 26,
        edgeSymbol: ['none', 'none'],
        label: {
          show: true,
          color: '#e4e4e7',
          formatter: '{b}',
        },
        force: {
          repulsion: 220,
          gravity: 0.15,
          edgeLength: 120,
        },
        data: nodeData,
        links: linkData,
      },
    ],
  }

  graphChart.setOption(option)

  graphChart.off('click')
  graphChart.on('click', (params) => {
    if (params?.dataType !== 'node') {
      return
    }
    const nodeId = params?.data?.id
    if (!nodeId) {
      return
    }
    closeGraph()
    openNote(Number(nodeId))
  })
}

async function openGraph() {
  if (graphVisible.value) {
    return
  }

  graphLoading.value = true
  graphVisible.value = true
  graphNodes.value = []
  graphEdges.value = []

  try {
    const res = await apiFetch('/api/graph/links')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json().catch(() => ({}))
    graphNodes.value = Array.isArray(data.nodes) ? data.nodes : []
    graphEdges.value = Array.isArray(data.edges) ? data.edges : []
  } catch (error) {
    graphVisible.value = false
    disposeGraphChart()

    return
  } finally {
    graphLoading.value = false
    await nextTick()
    // 如果没有关系数据，模板只展示“暂无关系数据”，避免黑屏。
    if (graphNodes.value.length === 0) {
      return
    }
    initGraphChart()
  }
}

function normalizeAssistantMode(mode) {
  const value = String(mode || '').trim().toLowerCase()
  return ['dialogue', 'assist', 'supervisor'].includes(value) ? value : 'dialogue'
}

function normalizeSceneMode(mode) {
  const value = String(mode || '').trim().toLowerCase()
  return value === 'diary' ? 'diary' : 'study'
}

function modeLabel(mode) {
  if (mode === 'assist') {
    return '智能伴写'
  }
  if (mode === 'supervisor') {
    return '超管模式'
  }
  return '对话模式'
}

function sceneLabel(mode) {
  return mode === 'diary' ? '日记场景' : '学习场景'
}

function getActiveChatSession() {
  return chatSessions.value.find((item) => item.session_id === activeSessionId.value) || null
}

function getSessionBoundModes(session = getActiveChatSession()) {
  const override = session?.session_id ? createdSessionModeOverrides.value[session.session_id] : null
  return {
    assistant_mode: normalizeAssistantMode(session?.assistant_mode || override?.assistant_mode || assistantMode.value),
    scene_mode: normalizeSceneMode(session?.scene_mode || override?.scene_mode || sceneMode.value),
  }
}

function applySessionModes(session) {
  const modes = getSessionBoundModes(session)
  assistantMode.value = modes.assistant_mode
  sceneMode.value = modes.scene_mode
}

function currentSessionModeText() {
  if (!activeSessionId.value) {
    return '当前未选择会话，请先新建会话并选择功能模式与应用场景。'
  }
  const { assistant_mode, scene_mode } = getSessionBoundModes()
  return `当前对话处于${modeLabel(assistant_mode)}，${sceneLabel(scene_mode)}`
}

function openSessionModePicker(noteId = activeNoteId.value) {
  if (!noteId) {
    chatStatus.value = '请先选择一篇笔记，再新建会话'
    return
  }
  const current = getActiveChatSession()
  const baseModes = getSessionBoundModes(current)
  sessionModePickerNoteId.value = noteId
  sessionModeDraftAssistant.value = baseModes.assistant_mode === 'supervisor' ? 'dialogue' : baseModes.assistant_mode
  sessionModeDraftScene.value = baseModes.scene_mode
  sessionModePickerVisible.value = true
}

function closeSessionModePicker() {
  sessionModePickerVisible.value = false
}

async function confirmCreateSessionWithMode() {
  const noteId = sessionModePickerNoteId.value || activeNoteId.value
  if (!noteId) {
    sessionModePickerVisible.value = false
    return
  }
  await createChatSession(noteId, {
    assistant_mode: sessionModeDraftAssistant.value,
    scene_mode: sessionModeDraftScene.value,
  })
  sessionModePickerVisible.value = false
}

async function loadChatSessions(noteId, preferredSessionId = null) {
  loadingSessions.value = true
  try {
    const res = await apiFetch(`/api/notes/${noteId}/chat-sessions`)
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const sessions = await res.json()
    chatSessions.value = (Array.isArray(sessions) ? sessions : []).map((item) => {
      const override = createdSessionModeOverrides.value[item.session_id] || null
      return {
        ...item,
        assistant_mode: normalizeAssistantMode(item.assistant_mode || override?.assistant_mode),
        scene_mode: normalizeSceneMode(item.scene_mode || override?.scene_mode),
      }
    })

    if (chatSessions.value.length === 0) {
      activeSessionId.value = null
      chatMessages.value = defaultChatMessages()
      openSessionModePicker(noteId)
      return
    }

    const targetSessionId =
      preferredSessionId && chatSessions.value.some((item) => item.session_id === preferredSessionId)
        ? preferredSessionId
        : chatSessions.value[0].session_id
    sessionModePickerVisible.value = false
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

async function createChatSession(noteId = activeNoteId.value, modeOverrides = null) {
  if (!noteId) {
    return
  }
  const boundAssistantMode = normalizeAssistantMode(modeOverrides?.assistant_mode || assistantMode.value)
  const boundSceneMode = normalizeSceneMode(modeOverrides?.scene_mode || sceneMode.value)
  try {
    const res = await apiFetch(`/api/notes/${noteId}/chat-sessions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        session_title: `会话 ${chatSessions.value.length + 1}`,
        assistant_mode: boundAssistantMode,
        scene_mode: boundSceneMode,
      }),
    })
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const created = await res.json()
    createdSessionModeOverrides.value[created.session_id] = {
      assistant_mode: boundAssistantMode,
      scene_mode: boundSceneMode,
    }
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
    sessionModePickerVisible.value = false
    const activeSession = chatSessions.value.find((item) => item.session_id === sessionId)
    applySessionModes(activeSession)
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
  const { assistant_mode, scene_mode } = getSessionBoundModes()
  let shouldRefreshWorkspaceAfterSend = false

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
  chatStatus.value =
    assistant_mode === 'assist'
      ? '智能伴写处理中...'
      : assistant_mode === 'supervisor'
        ? '超管模式处理中...'
        : 'AI 回复中...'
  chatInput.value = ''
  await scrollChatToBottom()

  try {
    if (assistant_mode === 'assist') {
      await runAssistModeMessage(text, assistantMsg, scene_mode)
    } else {
      const result = await runDialogueModeMessage(assistantMsg, assistant_mode, scene_mode)
      shouldRefreshWorkspaceAfterSend = !!result?.should_refresh_workspace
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
    if (shouldRefreshWorkspaceAfterSend) {
      await refreshWorkspaceAfterSupervisorOps()
    }
  }
}

async function refreshWorkspaceAfterSupervisorOps() {
  const currentNoteId = activeNoteId.value
  await loadFolders()
  await loadNotes()
  if (currentNoteId && notes.value.some((item) => item.note_id === currentNoteId)) {
    try {
      const res = await apiFetch(`/api/notes/${currentNoteId}`)
      if (res.ok) {
        const note = await res.json()
        titleInput.value = note.title
        contentInput.value = note.content_md
        noteFolderId.value = note.folder_id ?? null
        await loadNoteLinks(currentNoteId)
        await nextTick()
        autoResizeEditorTextarea()
      }
    } catch {
      // noop
    }
  }
}

async function runDialogueModeMessage(assistantMsg, boundAssistantMode, boundSceneMode) {
  const noteContext = `标题：${titleInput.value || '未命名笔记'}\n\n正文：\n${contentInput.value || ''}`
  const fileContext = buildAdditionalContext()
  const workspaceContext = boundAssistantMode === 'supervisor' ? buildWorkspaceOverviewContext() : ''
  const additionalContext = [fileContext, workspaceContext].filter(Boolean).join('\n\n')
  const payload = {
    current_note_content: noteContext,
    additional_context: additionalContext,
    assistant_mode: boundAssistantMode,
    scene_mode: boundSceneMode,
    messages: chatMessages.value.map((msg) => ({
      role: msg.role,
      content: msg.content,
    })),
  }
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
  let shouldRefreshWorkspace = false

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
        } else if (data.type === 'supervisor_ops') {
          shouldRefreshWorkspace = !!data.applied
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
  return { should_refresh_workspace: shouldRefreshWorkspace }
}

async function runAssistModeMessage(userPrompt, assistantMsg, boundSceneMode) {
  if (!activeNoteId.value) {
    assistantMsg.content = '请先选择一篇笔记，再使用智能伴写。'
    chatStatus.value = '未执行'
    return
  }
  if (!String(contentInput.value || '').trim()) {
    assistantMsg.content = '当前正文为空，请先写一点内容，再让我补充。'
    chatStatus.value = '未执行'
    return
  }

  augmentingNote.value = true
  try {
    const cleanNoteContent = stripExistingAiSupplement(contentInput.value)
    const additionalContext = buildAdditionalContext()
    const res = await apiFetch('/api/agent/augment-note', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        note_title: titleInput.value || '',
        note_content: cleanNoteContent,
        additional_context: additionalContext,
        user_prompt: userPrompt,
        assistant_mode: 'assist',
        scene_mode: boundSceneMode,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    const supplement = String(data.supplement_markdown || '').trim()
    if (!supplement) {
      throw new Error('模型返回为空')
    }

    const block = buildAiSupplementBlock(supplement, boundSceneMode)
    const merged = `${cleanNoteContent}\n\n${block}`.trim()
    contentInput.value = merged
    pendingSupplement.value = {
      previousContent: cleanNoteContent,
    }
    saveText.value = '已生成 AI 补充（待确认，未保存）'
    assistantMsg.content = '我已根据你的要求生成补充内容，你可以在正文末尾查看。请在下方选择“保留”或“不保留”。'
    chatStatus.value = '待确认是否保留'
    await nextTick()
    autoResizeEditorTextarea()
  } finally {
    augmentingNote.value = false
  }
}

function confirmKeepSupplement() {
  if (!pendingSupplement.value) {
    return
  }
  pendingSupplement.value = null
  chatStatus.value = '已保留 AI 补充（记得手动保存）'
}

async function discardSupplement() {
  if (!pendingSupplement.value) {
    return
  }
  contentInput.value = pendingSupplement.value.previousContent || ''
  pendingSupplement.value = null
  saveText.value = '已撤销 AI 补充（未保存）'
  chatStatus.value = '已撤销本次补充'
  await nextTick()
  autoResizeEditorTextarea()
}

function resolveIssueStart(issue) {
  if (!issue || !issue.wrong) {
    return -1
  }
  const text = contentInput.value || ''
  const rawStart = Number.isInteger(issue.start) ? issue.start : -1
  const rawEnd = Number.isInteger(issue.end) ? issue.end : -1
  if (rawStart >= 0 && rawEnd > rawStart && text.slice(rawStart, rawEnd) === issue.wrong) {
    return rawStart
  }
  return text.indexOf(issue.wrong)
}

function resolveGrammarIssueStart(issue) {
  if (!issue || !issue.original) {
    return -1
  }
  const text = contentInput.value || ''
  const rawStart = Number.isInteger(issue.start) ? issue.start : -1
  const rawEnd = Number.isInteger(issue.end) ? issue.end : -1
  if (rawStart >= 0 && rawEnd > rawStart && text.slice(rawStart, rawEnd) === issue.original) {
    return rawStart
  }
  return text.indexOf(issue.original)
}

function centerSelectionInTextarea(el, start, end) {
  el.focus()
  el.setSelectionRange(start, end)

  const style = window.getComputedStyle(el)
  const lineHeight = Number.parseFloat(style.lineHeight) || 20
  const textBefore = (el.value || '').slice(0, start)
  const logicalLineIndex = textBefore.split('\n').length - 1
  const targetTop = logicalLineIndex * lineHeight - el.clientHeight / 2 + lineHeight / 2
  const maxScroll = Math.max(0, el.scrollHeight - el.clientHeight)
  el.scrollTop = clamp(targetTop, 0, maxScroll)
}

async function locateTypoIssue(issue) {
  const start = resolveIssueStart(issue)
  if (start < 0) {
    proofreadStatus.value = `定位失败：未找到「${issue.wrong}」`
    return
  }
  if (editorViewMode.value === 'preview') {
    editorViewMode.value = 'split'
  }
  await nextTick()
  const el = editorTextareaRef.value
  if (!el) {
    if (vditorEditor) {
      proofreadStatus.value = 'Vditor 模式暂不支持高亮定位，请直接点击“修改”。'
      return
    }
    proofreadStatus.value = '定位失败：当前不是编辑模式'
    return
  }
  const end = start + String(issue.wrong || '').length
  centerSelectionInTextarea(el, start, end)
  proofreadStatus.value = `已定位「${issue.wrong}」`
}

function removeTypoIssue(issueId) {
  typoIssues.value = typoIssues.value.filter((item) => item.id !== issueId)
  if (typoIssues.value.length === 0) {
    proofreadStatus.value = '当前列表已处理完'
  }
}

function ignoreTypoIssue(issue) {
  removeTypoIssue(issue.id)
}

function removeGrammarIssue(issueId) {
  grammarIssues.value = grammarIssues.value.filter((item) => item.id !== issueId)
  if (grammarIssues.value.length === 0) {
    proofreadStatus.value = '当前病句列表已处理完'
  }
}

function ignoreGrammarIssue(issue) {
  removeGrammarIssue(issue.id)
}

async function applyTypoIssue(issue) {
  const start = resolveIssueStart(issue)
  const wrong = String(issue.wrong || '')
  const suggestion = String(issue.suggestion || '')
  if (start < 0 || !wrong || !suggestion) {
    removeTypoIssue(issue.id)
    proofreadStatus.value = `应用失败：未找到「${wrong || '目标文本'}」`
    return
  }
  if (editorViewMode.value === 'preview') {
    editorViewMode.value = 'split'
  }
  await nextTick()
  const el = editorTextareaRef.value
  const end = start + wrong.length
  if (el) {
    // 使用原生编辑 API 替换，尽量保留浏览器撤销栈（Ctrl+Z）。
    centerSelectionInTextarea(el, start, end)
    el.setRangeText(suggestion, start, end, 'select')
    el.dispatchEvent(new Event('input', { bubbles: true }))
    centerSelectionInTextarea(el, start, start + suggestion.length)
  } else {
    contentInput.value = `${contentInput.value.slice(0, start)}${suggestion}${contentInput.value.slice(end)}`
  }
  saveText.value = '已应用校对修改（未保存）'
  removeTypoIssue(issue.id)
  await nextTick()
  autoResizeEditorTextarea()
}

async function locateGrammarIssue(issue) {
  const start = resolveGrammarIssueStart(issue)
  if (start < 0) {
    proofreadStatus.value = `定位失败：未找到「${issue.original}」`
    return
  }
  if (editorViewMode.value === 'preview') {
    editorViewMode.value = 'split'
  }
  await nextTick()
  const el = editorTextareaRef.value
  if (!el) {
    if (vditorEditor) {
      proofreadStatus.value = 'Vditor 模式暂不支持高亮定位，请直接点击“修改”。'
      return
    }
    proofreadStatus.value = '定位失败：当前不是编辑模式'
    return
  }
  const end = start + String(issue.original || '').length
  centerSelectionInTextarea(el, start, end)
  proofreadStatus.value = '已定位病句片段'
}

async function applyGrammarIssue(issue) {
  const start = resolveGrammarIssueStart(issue)
  const original = String(issue.original || '')
  const suggestion = String(issue.suggestion || '')
  if (start < 0 || !original || !suggestion) {
    removeGrammarIssue(issue.id)
    proofreadStatus.value = `应用失败：未找到「${original || '目标文本'}」`
    return
  }
  if (editorViewMode.value === 'preview') {
    editorViewMode.value = 'split'
  }
  await nextTick()
  const el = editorTextareaRef.value
  const end = start + original.length
  if (el) {
    centerSelectionInTextarea(el, start, end)
    el.setRangeText(suggestion, start, end, 'select')
    el.dispatchEvent(new Event('input', { bubbles: true }))
    centerSelectionInTextarea(el, start, start + suggestion.length)
  } else {
    contentInput.value = `${contentInput.value.slice(0, start)}${suggestion}${contentInput.value.slice(end)}`
  }
  saveText.value = '已应用病句修改（未保存）'
  removeGrammarIssue(issue.id)
  await nextTick()
  autoResizeEditorTextarea()
}

async function runTypoProofread() {
  if (!activeNoteId.value) {
    proofreadStatus.value = '请先选择一篇笔记'
    return
  }
  if (!String(contentInput.value || '').trim()) {
    proofreadStatus.value = '当前笔记内容为空'
    typoIssues.value = []
    return
  }
  proofreading.value = true
  proofreadStatus.value = '校对中...'
  try {
    const res = await apiFetch('/api/agent/proofread/typos', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        note_title: titleInput.value || '',
        note_content: contentInput.value || '',
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    const raw = Array.isArray(data.issues) ? data.issues : []
    typoIssues.value = raw
      .map((item, idx) => ({
        id: `typo-${Date.now()}-${idx}`,
        wrong: String(item.wrong || '').trim(),
        suggestion: String(item.suggestion || '').trim(),
        explanation: String(item.explanation || '').trim(),
        start: Number.isInteger(item.start) ? item.start : -1,
        end: Number.isInteger(item.end) ? item.end : -1,
      }))
      .filter((item) => item.wrong && item.suggestion && item.wrong !== item.suggestion)

    proofreadStatus.value = typoIssues.value.length
      ? `发现 ${typoIssues.value.length} 处可疑错别字`
      : '未发现明显错别字'
  } catch (error) {
    typoIssues.value = []
    proofreadStatus.value = `校对失败：${error.message}`
  } finally {
    proofreading.value = false
  }
}

async function runGrammarProofread() {
  if (!activeNoteId.value) {
    proofreadStatus.value = '请先选择一篇笔记'
    return
  }
  if (!String(contentInput.value || '').trim()) {
    proofreadStatus.value = '当前笔记内容为空'
    grammarIssues.value = []
    return
  }
  proofreading.value = true
  proofreadStatus.value = '病句检测中...'
  try {
    const res = await apiFetch('/api/agent/proofread/grammar', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        note_title: titleInput.value || '',
        note_content: contentInput.value || '',
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    const raw = Array.isArray(data.issues) ? data.issues : []
    grammarIssues.value = raw
      .map((item, idx) => ({
        id: `grammar-${Date.now()}-${idx}`,
        original: String(item.original || '').trim(),
        suggestion: String(item.suggestion || '').trim(),
        explanation: String(item.explanation || '').trim(),
        start: Number.isInteger(item.start) ? item.start : -1,
        end: Number.isInteger(item.end) ? item.end : -1,
      }))
      .filter((item) => item.original && item.suggestion && item.original !== item.suggestion)

    proofreadStatus.value = grammarIssues.value.length
      ? `发现 ${grammarIssues.value.length} 处可疑病句`
      : '未发现明显病句'
  } catch (error) {
    grammarIssues.value = []
    proofreadStatus.value = `病句检测失败：${error.message}`
  } finally {
    proofreading.value = false
  }
}

function handleChatInputKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendMessage()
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
  if ((side === 'left' && leftPaneCollapsed.value) || (side === 'right' && rightPaneCollapsed.value)) {
    return
  }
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
    leftPaneCollapsed.value = false
    leftPaneWidth.value = DEFAULT_LEFT_PANE
    lastLeftPaneWidth.value = DEFAULT_LEFT_PANE
    return
  }
  if (side === 'right') {
    rightPaneCollapsed.value = false
    rightPaneWidth.value = DEFAULT_RIGHT_PANE
    lastRightPaneWidth.value = DEFAULT_RIGHT_PANE
  }
}

function toggleLeftPane() {
  if (leftPaneCollapsed.value) {
    leftPaneCollapsed.value = false
    const vw = viewportWidth()
    const otherRight = rightPaneCollapsed.value ? 0 : rightPaneWidth.value
    const maxLeft = Math.max(MIN_LEFT_PANE, vw - otherRight - MIN_CENTER_PANE)
    leftPaneWidth.value = clamp(lastLeftPaneWidth.value || DEFAULT_LEFT_PANE, MIN_LEFT_PANE, maxLeft)
    return
  }
  endResize()
  lastLeftPaneWidth.value = leftPaneWidth.value
  leftPaneCollapsed.value = true
}

function toggleRightPane() {
  if (rightPaneCollapsed.value) {
    rightPaneCollapsed.value = false
    const vw = viewportWidth()
    const otherLeft = leftPaneCollapsed.value ? 0 : leftPaneWidth.value
    const maxRight = Math.max(MIN_RIGHT_PANE, vw - otherLeft - MIN_CENTER_PANE)
    rightPaneWidth.value = clamp(lastRightPaneWidth.value || DEFAULT_RIGHT_PANE, MIN_RIGHT_PANE, maxRight)
    return
  }
  endResize()
  lastRightPaneWidth.value = rightPaneWidth.value
  rightPaneCollapsed.value = true
}

async function handleEditorPreviewClick(event) {
  const target = event.target instanceof Element ? event.target : null
  if (!target) {
    return
  }
  const linkEl = target.closest('a[data-note-link], a[href^="note://"]')
  if (!linkEl) {
    return
  }
  event.preventDefault()
  const encodedTitle =
    linkEl.getAttribute('data-note-link') ||
    (linkEl.getAttribute('href') || '').replace(/^note:\/\//, '')
  const decodedTitle = decodeURIComponent(encodedTitle).trim()
  const targetNote = notes.value.find((item) => String(item.title || '').trim() === decodedTitle)
  if (!targetNote) {
    saveText.value = `未找到标题为「${decodedTitle}」的笔记`
    return
  }
  await openNote(targetNote.note_id)
}

function autoResizeEditorTextarea() {
  const el = editorTextareaRef.value
  if (!el) {
    return
  }
  el.style.height = 'auto'
  const nextHeight = Math.max(260, el.scrollHeight)
  el.style.height = `${nextHeight}px`
}

watch(contentInput, async () => {
  await nextTick()
  autoResizeEditorTextarea()
  if (vditorEditor && !syncingFromVditor) {
    const current = vditorEditor.getValue()
    if (current !== contentInput.value) {
      syncingFromVditor = true
      vditorEditor.setValue(contentInput.value || '')
      syncingFromVditor = false
    }
  }
  await refreshEditorPreview()
})

watch(noteSearchKeyword, () => {
  runNoteSearchDebounced()
})

watch(editorViewMode, async (mode) => {
  if (mode === 'preview') {
    destroyVditorEditor()
    await refreshEditorPreview()
    return
  }
  await ensureVditorEditor()
  await nextTick()
  autoResizeEditorTextarea()
  await refreshEditorPreview()
})

watch(
  uiTheme,
  async () => {
    localStorage.setItem('pkm_theme', uiTheme.value)
    applyThemeToDocument()
    if (vditorEditor && editorViewMode.value !== 'preview') {
      destroyVditorEditor()
      await nextTick()
      await ensureVditorEditor()
    }
    await refreshEditorPreview()
  },
  { immediate: true }
)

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
  if (noteSearchTimer) {
    clearTimeout(noteSearchTimer)
    noteSearchTimer = null
  }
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
        class="relative shrink-0 overflow-y-auto border-r p-4 transition-[width,padding] duration-200"
        :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-900/40' : 'border-zinc-300 bg-zinc-50'"
        :style="{ width: leftPaneCollapsed ? '0px' : `${leftPaneWidth}px`, padding: leftPaneCollapsed ? '0px' : undefined, borderRightWidth: leftPaneCollapsed ? '0px' : undefined }"
      >
        <template v-if="!leftPaneCollapsed">
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-lg font-semibold">文件目录</h2>
          <div class="flex items-center gap-1">
            <button class="rounded bg-cyan-600 px-2 py-1 text-xs text-white" @click="createFolder">
              新文件夹
            </button>
            <button class="rounded bg-emerald-600 px-2 py-1 text-xs text-white" @click="createNote()">
              新建
            </button>
          </div>
        </div>
        <div class="mb-3">
          <input
            v-model="noteSearchKeyword"
            class="w-full rounded border px-2 py-1 text-xs outline-none"
            :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
            placeholder="搜索笔记标题或正文内容"
          />
          <div v-if="noteSearchLoading" class="mt-1 text-[11px] text-zinc-500">搜索中...</div>
          <div
            v-else-if="noteSearchActive() && noteSearchMatchedIds.size > 0"
            class="mt-1 text-[11px] text-zinc-500"
          >
            命中 {{ noteSearchMatchedIds.size }} 篇笔记
          </div>
          <div
            v-else-if="noteSearchActive() && notes.length > 0 && noteSearchMatchedIds.size === 0"
            class="mt-1 text-[11px] text-zinc-500"
          >
            未找到匹配笔记
          </div>
        </div>

        <div class="space-y-3 text-sm" :class="uiTheme === 'dark' ? 'text-zinc-300' : 'text-zinc-800'">
          <div
            v-for="folder in displayedFolders()"
            :key="folder.folder_id"
            class="rounded border p-2"
            :class="
              dragOverFolderId === folder.folder_id
                ? uiTheme === 'dark'
                  ? 'border-indigo-500 bg-zinc-900/80 ring-1 ring-indigo-500/40'
                  : 'border-indigo-400 bg-indigo-50 ring-1 ring-indigo-300/60'
                : uiTheme === 'dark'
                  ? 'border-zinc-700 bg-zinc-900/70'
                  : 'border-zinc-300 bg-white'
            "
            @contextmenu.prevent="openFolderContextMenu($event, folder)"
            @dragover.prevent="markDragOverFolder(folder.folder_id)"
            @drop="reorderNoteTo(folder.folder_id, null)"
          >
            <div class="mb-2 flex items-center justify-between gap-2">
              <button
                class="flex min-w-0 items-center gap-1 truncate text-left font-semibold"
                :title="folder.folder_name"
                @click.stop="toggleFolderExpanded(folder.folder_id)"
              >
                <span class="text-[10px]">{{ isFolderExpanded(folder.folder_id) ? '▼' : '▶' }}</span>
                <span class="truncate">📁 {{ folder.folder_name }}</span>
              </button>
              <div class="flex shrink-0 items-center gap-1">
                <button
                  class="rounded px-2 py-0.5 text-[10px]"
                  :class="uiTheme === 'dark' ? 'bg-zinc-800 text-zinc-200 hover:bg-zinc-700' : 'bg-zinc-200 text-zinc-700 hover:bg-zinc-300'"
                  @click="renameFolder(folder)"
                >
                  改名
                </button>
                <button
                  class="rounded px-2 py-0.5 text-[10px] text-white"
                  :class="uiTheme === 'dark' ? 'bg-rose-700 hover:bg-rose-600' : 'bg-rose-500 hover:bg-rose-400'"
                  @click="deleteFolder(folder)"
                >
                  删除
                </button>
              </div>
            </div>
            <ul v-show="isFolderExpanded(folder.folder_id)" class="space-y-1">
              <li
                v-for="note in notesInFolder(folder.folder_id)"
                :key="note.note_id"
                class="cursor-pointer rounded-lg px-3 py-2 transition-colors duration-150"
                :class="
                  activeNoteId === note.note_id
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : dragOverNoteId === note.note_id
                      ? uiTheme === 'dark'
                        ? 'border border-indigo-500 bg-zinc-800 text-zinc-100 shadow-sm'
                        : 'border border-indigo-400 bg-indigo-50 text-zinc-900 shadow-sm'
                    : uiTheme === 'dark'
                      ? 'bg-zinc-900/70 text-zinc-300 hover:bg-zinc-800'
                      : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'
                "
                :title="note.title"
                @click="openNote(note.note_id)"
                draggable="true"
                @dragstart="handleNoteDragStart(note, $event)"
                @dragend="handleNoteDragEnd"
                @dragover.prevent="markDragOverNote(folder.folder_id, note.note_id)"
                @drop="reorderNoteTo(folder.folder_id, note.note_id)"
              >
                <div
                  v-if="dragOverNoteId === note.note_id"
                  class="mb-1 h-0.5 rounded-full"
                  :class="uiTheme === 'dark' ? 'bg-indigo-400' : 'bg-indigo-500'"
                ></div>
                <span class="block truncate whitespace-nowrap">{{ note.title }}</span>
              </li>
              <li v-if="notesInFolder(folder.folder_id).length === 0" class="px-1 text-xs text-zinc-500">（空文件夹）</li>
            </ul>
          </div>

          <div
            v-if="!noteSearchActive() || uncategorizedNotes().length > 0"
            class="rounded border p-2"
            :class="
              draggingNoteId && dragOverFolderId === null
                ? uiTheme === 'dark'
                  ? 'border-indigo-500 bg-zinc-900/70 ring-1 ring-indigo-500/40'
                  : 'border-indigo-400 bg-indigo-50 ring-1 ring-indigo-300/60'
                : uiTheme === 'dark'
                  ? 'border-zinc-700 bg-zinc-900/60'
                  : 'border-zinc-300 bg-white'
            "
            @dragover.prevent="markDragOverFolder(null)"
            @drop="reorderNoteTo(null, null)"
          >
            <div class="mb-2 font-semibold">🗂️ 未分类</div>
            <ul class="space-y-1">
              <li
                v-for="note in uncategorizedNotes()"
                :key="note.note_id"
                class="cursor-pointer rounded-lg px-3 py-2 transition-colors duration-150"
                :class="
                  activeNoteId === note.note_id
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : dragOverNoteId === note.note_id
                      ? uiTheme === 'dark'
                        ? 'border border-indigo-500 bg-zinc-800 text-zinc-100 shadow-sm'
                        : 'border border-indigo-400 bg-indigo-50 text-zinc-900 shadow-sm'
                    : uiTheme === 'dark'
                      ? 'bg-zinc-900/70 text-zinc-300 hover:bg-zinc-800'
                      : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'
                "
                :title="note.title"
                @click="openNote(note.note_id)"
                draggable="true"
                @dragstart="handleNoteDragStart(note, $event)"
                @dragend="handleNoteDragEnd"
                @dragover.prevent="markDragOverNote(null, note.note_id)"
                @drop="reorderNoteTo(null, note.note_id)"
              >
                <div
                  v-if="dragOverNoteId === note.note_id"
                  class="mb-1 h-0.5 rounded-full"
                  :class="uiTheme === 'dark' ? 'bg-indigo-400' : 'bg-indigo-500'"
                ></div>
                <span class="block truncate whitespace-nowrap">{{ note.title }}</span>
              </li>
              <li v-if="uncategorizedNotes().length === 0" class="px-1 text-xs text-zinc-500">暂无未分类笔记</li>
            </ul>
          </div>
        </div>

        <div class="mt-2">
          <div v-if="loadingNotes" class="text-xs text-zinc-500">加载列表中...</div>
          <div v-if="!loadingNotes && notes.length === 0" class="text-xs text-zinc-500">
            暂无笔记，点右上角“新建”
          </div>
        </div>

        <button
          class="mt-4 w-full rounded px-2 py-2 text-xs transition disabled:cursor-not-allowed disabled:opacity-50"
          :class="
            uiTheme === 'dark'
              ? 'bg-zinc-700 text-zinc-100 hover:bg-zinc-600'
              : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'
          "
          :disabled="notes.length === 0"
          @click="openGraph"
        >
          关系图谱
        </button>

        <div
          v-if="folderContextMenu.visible"
          class="fixed z-40 w-40 rounded border p-1 shadow-lg"
          :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
          :style="{ left: `${folderContextMenu.x}px`, top: `${folderContextMenu.y}px` }"
          @click.stop
        >
          <div class="px-2 py-1 text-[11px] opacity-70">📁 {{ folderContextMenu.folderName }}</div>
          <button
            class="mt-1 w-full rounded px-2 py-1 text-left text-xs"
            :class="uiTheme === 'dark' ? 'hover:bg-zinc-800' : 'hover:bg-zinc-100'"
            @click="createNoteInFolderByContext"
          >
            在此新建笔记
          </button>
        </div>
        </template>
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
        <div class="mb-3 flex items-center gap-2">
          <h2 class="text-lg font-semibold">编辑器（Layer 2）</h2>
          <span class="text-xs text-zinc-400">{{ saveText }}</span>
        </div>
        <input
          v-model="titleInput"
          class="mb-4 w-full border-b bg-transparent pb-2 text-2xl font-semibold outline-none transition-colors"
          :class="uiTheme === 'dark' ? 'border-zinc-700 text-zinc-100 placeholder-zinc-500 focus:border-indigo-500' : 'border-zinc-300 text-zinc-900 placeholder-zinc-400 focus:border-indigo-500'"
          placeholder="笔记标题"
        />
        <div class="mb-2 flex items-center gap-2 text-xs">
          <span :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-700'">所属文件夹：</span>
          <select
            v-model="noteFolderId"
            class="rounded border px-2 py-1 outline-none"
            :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
          >
            <option :value="null">未分类</option>
            <option v-for="folder in folders" :key="folder.folder_id" :value="folder.folder_id">
              {{ folder.folder_name }}
            </option>
          </select>
          <button class="rounded bg-cyan-600 px-2 py-1 text-white" @click="createFolder">+ 新文件夹</button>
        </div>
        <div class="mb-2 flex items-center gap-2 text-xs text-zinc-400">
          <span>显示模式：</span>
          <button
            class="rounded px-2 py-1"
            :class="
              editorViewMode === 'edit'
                ? 'bg-indigo-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-800'
            "
            @click="editorViewMode = 'edit'"
          >
            编辑
          </button>
          <button
            class="rounded px-2 py-1"
            :class="
              editorViewMode === 'split'
                ? 'bg-indigo-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-800'
            "
            @click="editorViewMode = 'split'"
          >
            分屏
          </button>
          <button
            class="rounded px-2 py-1"
            :class="
              editorViewMode === 'preview'
                ? 'bg-indigo-600 text-white'
                : uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-300'
                  : 'border border-zinc-300 bg-white text-zinc-800'
            "
            @click="editorViewMode = 'preview'"
          >
            预览
          </button>
        </div>
        <div class="mb-2 text-xs text-zinc-500">
          {{ editorViewMode === 'edit' ? '当前为源码编辑模式：Markdown 语法会显示为原始文本。' : '当前已开启 Markdown 渲染。' }}
        </div>
        <div class="flex h-[72%] min-h-0 flex-col gap-2">
          <div
            v-if="editorViewMode !== 'preview'"
            ref="vditorEditorRef"
            class="editor-host min-h-[150px] w-full flex-1 overflow-hidden rounded-xl border text-sm shadow-sm"
            :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900' : 'border-zinc-300 bg-white'"
          ></div>
          <div
            v-if="editorViewMode !== 'edit'"
            class="markdown-content min-h-[150px] flex-1 overflow-y-auto rounded-xl border p-3 text-sm shadow-sm"
            :class="uiTheme === 'dark' ? 'border-zinc-700 bg-zinc-900 text-zinc-100' : 'border-zinc-300 bg-white text-zinc-900'"
            ref="editorPreviewRef"
            @click="handleEditorPreviewClick"
          />
        </div>
        <div
          class="mt-3 rounded border p-2 text-xs"
          :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950' : 'border-zinc-300 bg-white'"
        >
          <div class="mb-2" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-600'">双向链接（[[标题]]）</div>
          <div class="mb-2">
            <span class="mr-2 text-zinc-500">我链接到：</span>
            <button
              v-for="item in outgoingLinks"
              :key="`out-${item.note_id}`"
              class="mr-1 mb-1 rounded px-2 py-1"
              :class="
                uiTheme === 'dark'
                  ? 'bg-zinc-800 text-zinc-100 hover:bg-zinc-700'
                  : 'border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-100'
              "
              @click="openNote(item.note_id)"
            >
              {{ item.title }}
            </button>
            <span v-if="outgoingLinks.length === 0" class="text-zinc-600">暂无</span>
          </div>
          <div>
            <span class="mr-2 text-zinc-500">谁链接我：</span>
            <button
              v-for="item in incomingLinks"
              :key="`in-${item.note_id}`"
              class="mr-1 mb-1 rounded bg-indigo-900/60 px-2 py-1 text-indigo-100 hover:bg-indigo-800"
              @click="openNote(item.note_id)"
            >
              {{ item.title }}
            </button>
            <span v-if="incomingLinks.length === 0" class="text-zinc-600">暂无</span>
          </div>
        </div>
        <div class="mt-3 flex gap-2">
          <button
            class="rounded bg-emerald-700 px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:bg-zinc-700"
            :disabled="ragRecommending || !activeNoteId"
            @click="recommendRelatedNotes"
          >
            {{ ragRecommending ? '推荐中...' : '智能推荐相关文章' }}
          </button>
        </div>
        <div
          class="mt-3 rounded border p-2 text-xs"
          :class="uiTheme === 'dark' ? 'border-zinc-800 bg-zinc-950' : 'border-zinc-300 bg-white'"
        >
          <div class="mb-2" :class="uiTheme === 'dark' ? 'text-zinc-400' : 'text-zinc-700'">{{ ragRecommendText }}</div>
          <div>
            <button
              v-for="item in ragRecommendedNotes"
              :key="`rag-${item.note_id}`"
              class="mr-1 mb-1 rounded px-2 py-1"
              :class="
                uiTheme === 'dark'
                  ? 'bg-emerald-900/60 text-emerald-100 hover:bg-emerald-800'
                  : 'border border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
              "
              @click="openNote(item.note_id)"
            >
              {{ item.title }}
            </button>
            <span v-if="ragRecommendedNotes.length === 0" class="text-zinc-600">暂无推荐</span>
          </div>
          <div
            v-if="ragLinkConfirmVisible"
            class="mt-2 rounded border p-2"
            :class="
              uiTheme === 'dark'
                ? 'border-emerald-800/60 bg-emerald-950/30 text-zinc-200'
                : 'border-emerald-300 bg-emerald-50 text-zinc-800'
            "
          >
            <div class="mb-2">是否将以上文章用双向链接建立关联？</div>
            <div class="flex gap-2">
              <button class="rounded bg-emerald-700 px-2 py-1 text-white" @click="confirmBuildRagLinks">是</button>
              <button
                class="rounded px-2 py-1 text-white"
                :class="uiTheme === 'dark' ? 'bg-zinc-700' : 'bg-zinc-500'"
                @click="rejectBuildRagLinks"
              >
                否
              </button>
            </div>
          </div>
        </div>
        <div class="mt-3 flex gap-2">
          <button class="rounded bg-indigo-500 px-4 py-2 text-sm font-medium text-white" @click="saveCurrentNote">
            保存
          </button>
          <button class="rounded bg-rose-600 px-4 py-2 text-sm font-medium text-white" @click="deleteCurrentNote">
            删除
          </button>
        </div>
      </main>

      <div
        v-if="!rightPaneCollapsed"
        class="w-1 shrink-0 cursor-col-resize bg-zinc-800/80 transition hover:bg-indigo-500"
        @mousedown="beginResize('right', $event)"
        @dblclick="resetPaneWidth('right')"
      ></div>

      <section
        class="min-w-0 shrink-0 overflow-y-auto p-4 transition-[width,padding] duration-200"
        :class="uiTheme === 'dark' ? 'bg-zinc-950/30 text-zinc-100' : 'bg-zinc-100 text-zinc-900'"
        :style="{ width: rightPaneCollapsed ? '0px' : `${rightPaneWidth}px`, padding: rightPaneCollapsed ? '0px' : undefined }"
      >
        <template v-if="!rightPaneCollapsed">
        <div class="mb-4 flex items-center justify-between">
          <h2 class="text-lg font-semibold">AI 侧边栏（流式已接入）</h2>
        </div>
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
      </section>
    </div>
    <div
      v-if="graphVisible"
      class="absolute inset-0 z-30 flex items-center justify-center bg-black/70 p-4"
    >
      <div class="relative h-[70vh] w-[85vw] max-w-[980px] rounded border border-zinc-800 bg-zinc-950 p-3 shadow-xl">
        <div class="mb-2 flex items-center justify-between">
          <div class="text-sm font-semibold text-zinc-200">关系图谱</div>
          <button
            class="rounded bg-zinc-800 px-2 py-1 text-xs text-zinc-100 hover:bg-zinc-700"
            @click="closeGraph"
          >
            关闭
          </button>
        </div>
        <div
          v-if="graphLoading"
          class="flex h-full items-center justify-center text-xs text-zinc-500"
        >
          加载中...
        </div>
        <div
          v-else-if="graphNodes.length === 0"
          class="flex h-full items-center justify-center text-xs text-zinc-500"
        >
          暂无关系数据（当前账号没有双向链接）
        </div>
        <div v-else ref="graphContainerRef" class="h-full w-full" />
      </div>
    </div>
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
