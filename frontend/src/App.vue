<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import 'vditor/dist/index.css'
import {
  apiBase,
  apiFetch,
  authHeaders,
  authToken,
} from './api/http'
import {
  authError,
  authMode,
  authNickname,
  authPassword,
  authStatus,
  authUser,
  authUsername,
  changeNickname,
  changePassword,
  checkDb,
  checkHealth,
  currentAvatarText,
  currentDisplayName,
  dbText,
  healthText,
  loadCurrentUser,
  logout,
  registerPostLoginHook,
  registerPostLogoutHook,
  submitAuth,
  toggleAuthMode,
  toggleUserMenu,
  userMenuOpen,
} from './composables/useAuth'
import {
  closeFolderContextMenu,
  createFolder,
  deleteFolder,
  expandedFolders,
  folderContextMenu,
  folderStatus,
  folders,
  isFolderExpanded,
  loadFolders,
  openFolderContextMenu,
  registerPostFolderDeleteHook,
  renameFolder,
  toggleFolderExpanded,
} from './composables/useFolders'
import {
  activeNoteId,
  contentInput,
  createNote,
  createNoteInFolderByContext,
  deleteCurrentNote,
  displayedFolders,
  dragOverFolderId,
  dragOverNoteId,
  draggingNoteId,
  handleNoteDragEnd,
  handleNoteDragStart,
  incomingLinks,
  loadNoteLinks,
  loadNotes,
  loadingNotes,
  markDragOverFolder,
  markDragOverNote,
  noteContentSearchCache,
  noteFolderId,
  noteMatchesSearch,
  noteSearchActive,
  noteSearchKeyword,
  noteSearchLoading,
  noteSearchMatchedIds,
  notes,
  notesInFolder,
  openNote,
  outgoingLinks,
  registerPostNoteDeleteHook,
  registerPostNoteOpenHook,
  reorderNoteTo,
  runNoteSearchDebounced,
  saveCurrentNote,
  saveText,
  titleInput,
  uncategorizedNotes,
} from './composables/useNotes'
import {
  applyThemeToDocument,
  toggleTheme,
  uiTheme,
} from './composables/useLayout'
import {
  autoResizeEditorTextarea,
  destroyVditorEditor,
  editorPreviewRef,
  editorTextareaRef,
  editorViewMode,
  ensureVditorEditor,
  handleEditorPreviewClick,
  refreshEditorPreview,
  renderMarkdown,
  toWikiMarkdown,
  vditorEditorRef,
} from './composables/useEditor'
import {
  activeSessionId,
  applySessionModes,
  assistantMode,
  autoScrollEnabled,
  buildAdditionalContext,
  buildWorkspaceOverviewContext,
  canSendMessage,
  chatInput,
  chatListRef,
  chatMessages,
  chatSessions,
  chatStatus,
  clearContextFiles,
  closeSessionModePicker,
  confirmCreateSessionWithMode,
  contextFileInputRef,
  contextFiles,
  contextUploadStatus,
  contextUploadTooltip,
  createChatSession,
  createdSessionModeOverrides,
  currentSessionModeText,
  defaultChatMessages,
  deleteActiveChatSession,
  formatAiError,
  getActiveChatSession,
  getSessionBoundModes,
  handleChatInputKeydown,
  handleChatScroll,
  handleContextFileChange,
  isStreaming,
  loadChatSessions,
  loadingSessions,
  modeLabel,
  normalizeAssistantMode,
  normalizeSceneMode,
  openChatSession,
  openSessionModePicker,
  removeContextFile,
  renameActiveChatSession,
  sceneLabel,
  sceneMode,
  scrollChatToBottom,
  sendMessage,
  sessionModeDraftAssistant,
  sessionModeDraftScene,
  sessionModePickerNoteId,
  sessionModePickerVisible,
  triggerContextFileUpload,
  uploadingContextFile,
} from './composables/useChat'
import {
  AI_SUPPLEMENT_END,
  AI_SUPPLEMENT_START,
  RAG_LINK_BLOCK_END,
  RAG_LINK_BLOCK_START,
  augmentingNote,
  buildAiSupplementBlock,
  buildRagLinkBlock,
  clearPendingSupplement,
  clearRagRecommendResult,
  pendingSupplement,
  ragLinkConfirmVisible,
  ragRecommendText,
  ragRecommendedNotes,
  ragRecommending,
  stripExistingAiSupplement,
  stripExistingRagLinkBlock,
} from './composables/useAugment'

const proofreadExpanded = ref(false)
const sessionListExpanded = ref(false)
const aiToolboxExpanded = ref(true)
const proofreadStatus = ref('未检测')
const proofreading = ref(false)
const typoIssues = ref([])
const grammarIssues = ref([])
const graphVisible = ref(false)
const graphLoading = ref(false)
const graphNodes = ref([])
const graphEdges = ref([])
const graphContainerRef = ref(null)
let graphChart = null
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

function clearTypoIssues() {
  typoIssues.value = []
  grammarIssues.value = []
  proofreadStatus.value = '未检测'
}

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
  clearPendingSupplement()
  clearRagRecommendResult()
  clearTypoIssues()
  clearContextFiles()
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
  clearPendingSupplement()
  clearRagRecommendResult()
  clearTypoIssues()
  await nextTick()
  autoResizeEditorTextarea()
  await loadChatSessions(note.note_id)
})

registerPostNoteDeleteHook(() => {
  chatSessions.value = []
  activeSessionId.value = null
  chatMessages.value = defaultChatMessages()
  clearPendingSupplement()
  clearRagRecommendResult()
  clearTypoIssues()
})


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
