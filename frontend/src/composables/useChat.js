import { nextTick, ref } from 'vue'
import { apiFetch } from '../api/http'
import {
  folders,
  loadFolders,
} from './useFolders'
import {
  activeNoteId,
  contentInput,
  loadNoteLinks,
  loadNotes,
  noteFolderId,
  notes,
  notesInFolder,
  saveText,
  titleInput,
  uncategorizedNotes,
} from './useNotes'
import { autoResizeEditorTextarea } from './useEditor'
import {
  augmentingNote,
  buildAiSupplementBlock,
  pendingSupplement,
  stripExistingAiSupplement,
} from './useAugment'

export function defaultChatMessages() {
  return [
    {
      role: 'assistant',
      content: '你好，我是右侧 AI 助手。现在已切到真实流式模式，发送后会逐字显示回复。',
    },
  ]
}

export const chatSessions = ref([])
export const createdSessionModeOverrides = ref({})
export const activeSessionId = ref(null)
export const loadingSessions = ref(false)
export const chatInput = ref('')
export const chatStatus = ref('待发送')
export const isStreaming = ref(false)

export const assistantMode = ref('dialogue')
export const sceneMode = ref('study')
export const sessionModePickerVisible = ref(false)
export const sessionModePickerNoteId = ref(null)
export const sessionModeDraftAssistant = ref('dialogue')
export const sessionModeDraftScene = ref('study')

export const contextFileInputRef = ref(null)
export const uploadingContextFile = ref(false)
export const contextUploadStatus = ref('未上传文件')
export const contextFiles = ref([])

export const chatListRef = ref(null)
export const autoScrollEnabled = ref(true)
export const chatMessages = ref(defaultChatMessages())

export function triggerContextFileUpload() {
  contextFileInputRef.value?.click()
}

export function removeContextFile(fileId) {
  contextFiles.value = contextFiles.value.filter((item) => item.file_id !== fileId)
  contextUploadStatus.value = contextFiles.value.length ? '已更新文件上下文' : '已清空文件上下文'
}

export function clearContextFiles() {
  contextFiles.value = []
  contextUploadStatus.value = '已清空文件上下文'
}

export function buildAdditionalContext() {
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

export function buildWorkspaceOverviewContext() {
  const folderLines = folders.value.map((folder) => {
    const folderNotes = notesInFolder(folder.folder_id, false).map((item) => item.title).slice(0, 12)
    return `- 文件夹「${folder.folder_name}」: ${folderNotes.length ? folderNotes.join('、') : '（空）'}`
  })
  const uncategorized = uncategorizedNotes(false).map((item) => item.title).slice(0, 12)
  const uncategorizedLine = `- 未分类: ${uncategorized.length ? uncategorized.join('、') : '（空）'}`
  return ['当前知识库目录概览：', ...folderLines, uncategorizedLine].join('\n')
}

export function canSendMessage() {
  return !!String(chatInput.value || '').trim() && !isStreaming.value && !augmentingNote.value && !!activeSessionId.value
}

export function contextUploadTooltip() {
  const count = contextFiles.value.length
  const base = '上传文件（支持 txt/md/docx/pdf）'
  if (!count) {
    return `${base}\n${contextUploadStatus.value || '未上传文件'}`
  }
  const latest = contextFiles.value[0]
  return `${base}\n已载入 ${count} 个文件，最近：${latest?.filename || '未知文件'}`
}

export async function handleContextFileChange(event) {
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

export function normalizeAssistantMode(mode) {
  const value = String(mode || '').trim().toLowerCase()
  return ['dialogue', 'assist', 'supervisor'].includes(value) ? value : 'dialogue'
}

export function normalizeSceneMode(mode) {
  const value = String(mode || '').trim().toLowerCase()
  return value === 'diary' ? 'diary' : 'study'
}

export function modeLabel(mode) {
  if (mode === 'assist') {
    return '智能伴写'
  }
  if (mode === 'supervisor') {
    return '超管模式'
  }
  return '对话模式'
}

export function sceneLabel(mode) {
  return mode === 'diary' ? '日记场景' : '学习场景'
}

export function getActiveChatSession() {
  return chatSessions.value.find((item) => item.session_id === activeSessionId.value) || null
}

export function getSessionBoundModes(session = getActiveChatSession()) {
  const override = session?.session_id ? createdSessionModeOverrides.value[session.session_id] : null
  return {
    assistant_mode: normalizeAssistantMode(session?.assistant_mode || override?.assistant_mode || assistantMode.value),
    scene_mode: normalizeSceneMode(session?.scene_mode || override?.scene_mode || sceneMode.value),
  }
}

export function applySessionModes(session) {
  const modes = getSessionBoundModes(session)
  assistantMode.value = modes.assistant_mode
  sceneMode.value = modes.scene_mode
}

export function currentSessionModeText() {
  if (!activeSessionId.value) {
    return '当前未选择会话，请先新建会话并选择功能模式与应用场景。'
  }
  const { assistant_mode, scene_mode } = getSessionBoundModes()
  return `当前对话处于${modeLabel(assistant_mode)}，${sceneLabel(scene_mode)}`
}

export function openSessionModePicker(noteId = activeNoteId.value) {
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

export function closeSessionModePicker() {
  sessionModePickerVisible.value = false
}

export async function confirmCreateSessionWithMode() {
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

export async function loadChatSessions(noteId, preferredSessionId = null) {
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

export async function createChatSession(noteId = activeNoteId.value, modeOverrides = null) {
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

export async function renameActiveChatSession() {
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

export async function deleteActiveChatSession() {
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

export async function openChatSession(sessionId) {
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

export async function persistSessionMessages() {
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

export function currentSessionNeedsAutoTitle() {
  const current = chatSessions.value.find((item) => item.session_id === activeSessionId.value)
  if (!current) {
    return false
  }
  const title = String(current.session_title || '').trim()
  return title.startsWith('会话') || title === '新会话' || title === '未命名会话'
}

export async function maybeAutoTitleSession() {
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

export async function sendMessage() {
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

export async function refreshWorkspaceAfterSupervisorOps() {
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

export async function runDialogueModeMessage(assistantMsg, boundAssistantMode, boundSceneMode) {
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

export async function runAssistModeMessage(userPrompt, assistantMsg, boundSceneMode) {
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

export function handleChatInputKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    sendMessage()
  }
}

export function formatAiError(rawMessage) {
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

export async function scrollChatToBottom() {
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

export function handleChatScroll() {
  if (!chatListRef.value) {
    return
  }
  const el = chatListRef.value
  const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  autoScrollEnabled.value = distanceFromBottom < 24
}
