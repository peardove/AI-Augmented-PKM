import { nextTick, ref } from 'vue'
import { apiFetch } from '../api/http'
import { loadFolders } from './useFolders'
import { loadNotes } from './useNotes'
import { formatAiError, refreshWorkspaceAfterSupervisorOps } from './useChat'

export const supervisorViewActive = ref(false)
export const supervisorSessionId = ref(null)
export const supervisorSessions = ref([])
export const supervisorMessages = ref([])
export const supervisorChatStatus = ref('待发送')
export const supervisorIsStreaming = ref(false)
export const supervisorInput = ref('')
export const supervisorHistoryExpanded = ref(true)
export const supervisorLogExpanded = ref(true)
export const supervisorActions = ref([])
export const globalSessionSearchQuery = ref('')
export const globalSessionSearchResults = ref([])

export function defaultSupervisorMessages() {
  return [
    {
      role: 'assistant',
      content:
        '已进入超管模式。你可以用自然语言创建文件夹与笔记、移动笔记；修改某篇笔记全文时会先生成待确认项，需你在下方确认后才会写入数据库。工作区目录由服务端自动提供给模型，请让模型使用 JSON 中的 note_id / folder_id。',
    },
  ]
}

export async function loadSupervisorSessionsList() {
  try {
    const res = await apiFetch('/api/supervisor/sessions')
    if (!res.ok) {
      return
    }
    supervisorSessions.value = await res.json()
  } catch {
    supervisorSessions.value = []
  }
}

export async function loadSupervisorActions() {
  if (!supervisorSessionId.value) {
    supervisorActions.value = []
    return
  }
  try {
    const res = await apiFetch(
      `/api/supervisor/actions?session_id=${supervisorSessionId.value}`,
    )
    if (!res.ok) {
      return
    }
    supervisorActions.value = await res.json()
  } catch {
    supervisorActions.value = []
  }
}

export async function loadSupervisorMessagesForSession(sessionId) {
  supervisorSessionId.value = sessionId
  try {
    const res = await apiFetch(`/api/supervisor/messages/${sessionId}`)
    if (!res.ok) {
      return
    }
    const data = await res.json()
    const msgs = data.messages || []
    supervisorMessages.value = msgs.length ? msgs : defaultSupervisorMessages()
  } catch {
    supervisorMessages.value = defaultSupervisorMessages()
  }
  await loadSupervisorActions()
}

export async function persistSupervisorMessages() {
  if (!supervisorSessionId.value) {
    return
  }
  try {
    await apiFetch(`/api/supervisor/sessions/${supervisorSessionId.value}/messages`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: supervisorMessages.value.map((m) => ({ role: m.role, content: m.content })),
      }),
    })
  } catch {
    // noop
  }
}

export async function enterSupervisor() {
  try {
    const res = await apiFetch('/api/supervisor/sessions', { method: 'POST' })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || '创建超管会话失败')
    }
    await loadSupervisorSessionsList()
    await loadSupervisorMessagesForSession(data.session_id)
    supervisorViewActive.value = true
    supervisorChatStatus.value = '就绪'
  } catch (e) {
    supervisorChatStatus.value = `进入超管失败：${e.message}`
  }
}

export function exitSupervisor() {
  supervisorViewActive.value = false
  supervisorChatStatus.value = '待发送'
}

export async function selectSupervisorSession(id) {
  await loadSupervisorMessagesForSession(id)
}

export async function sendSupervisorMessage() {
  const text = supervisorInput.value.trim()
  if (!text || supervisorIsStreaming.value || !supervisorSessionId.value) {
    return
  }
  supervisorMessages.value.push({ role: 'user', content: text })
  const asst = { role: 'assistant', content: '' }
  supervisorMessages.value.push(asst)
  supervisorInput.value = ''
  supervisorIsStreaming.value = true
  supervisorChatStatus.value = '处理中...'
  await nextTick()
  try {
    const response = await apiFetch('/api/supervisor/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id: supervisorSessionId.value,
        messages: supervisorMessages.value.map((m) => ({ role: m.role, content: m.content })),
      }),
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
          let data
          try {
            data = JSON.parse(raw)
          } catch {
            continue
          }
          if (data.type === 'token') {
            asst.content += data.content
            supervisorMessages.value = [...supervisorMessages.value]
          } else if (data.type === 'tool_result') {
            await loadFolders()
            await loadNotes()
            await refreshWorkspaceAfterSupervisorOps()
            await loadSupervisorActions()
            await loadSupervisorSessionsList()
          } else if (data.type === 'done') {
            doneReceived = true
            supervisorChatStatus.value = '回复完成'
          } else if (data.type === 'error') {
            asst.content += `\n[错误] ${formatAiError(data.content)}`
            supervisorMessages.value = [...supervisorMessages.value]
            supervisorChatStatus.value = '失败'
          }
        }
      }
    }
    if (!doneReceived && supervisorChatStatus.value !== '失败') {
      supervisorChatStatus.value = '已结束'
    }
  } catch (error) {
    asst.content += `\n[网络异常] ${formatAiError(error.message)}`
    supervisorMessages.value = [...supervisorMessages.value]
    supervisorChatStatus.value = '请求失败'
  } finally {
    supervisorIsStreaming.value = false
    await persistSupervisorMessages()
  }
}

export function supervisorHandleKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendSupervisorMessage()
  }
}

export async function confirmPendingModify(actionId) {
  try {
    const res = await apiFetch(`/api/supervisor/modify/${actionId}/confirm`, { method: 'POST' })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    await loadSupervisorActions()
    await loadFolders()
    await loadNotes()
    await refreshWorkspaceAfterSupervisorOps()
  } catch (e) {
    supervisorChatStatus.value = `确认失败：${e.message}`
  }
}

export async function rejectPendingModify(actionId) {
  try {
    const res = await apiFetch(`/api/supervisor/modify/${actionId}/reject`, { method: 'POST' })
    if (!res.ok) {
      const data = await res.json().catch(() => ({}))
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    await loadSupervisorActions()
  } catch (e) {
    supervisorChatStatus.value = `拒绝失败：${e.message}`
  }
}

export async function searchGlobalSessions() {
  const q = globalSessionSearchQuery.value.trim()
  if (!q) {
    globalSessionSearchResults.value = []
    return
  }
  try {
    const res = await apiFetch(`/api/chat-sessions/search?q=${encodeURIComponent(q)}`)
    if (!res.ok) {
      return
    }
    const data = await res.json()
    globalSessionSearchResults.value = data.sessions || []
  } catch {
    globalSessionSearchResults.value = []
  }
}
