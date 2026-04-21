import { nextTick, ref } from 'vue'

import { apiFetch } from '../api/http'
import { registerPostLogoutHook } from './useAuth'
import {
  activeNoteId,
  contentInput,
  registerPostNoteDeleteHook,
  registerPostNoteOpenHook,
  saveCurrentNote,
  saveText,
  titleInput,
} from './useNotes'
import { autoResizeEditorTextarea } from './useEditor'
import { chatStatus } from './useChat'

export const AI_SUPPLEMENT_START = '<!-- AI_SUPPLEMENT_START -->'
export const AI_SUPPLEMENT_END = '<!-- AI_SUPPLEMENT_END -->'
export const RAG_LINK_BLOCK_START = '<!-- RAG_RELATED_LINKS_START -->'
export const RAG_LINK_BLOCK_END = '<!-- RAG_RELATED_LINKS_END -->'

export const augmentingNote = ref(false)
export const pendingSupplement = ref(null)

export const ragRecommending = ref(false)
export const ragRecommendText = ref('尚未推荐')
export const ragRecommendedNotes = ref([])
export const ragLinkConfirmVisible = ref(false)

export function stripExistingAiSupplement(source) {
  const text = String(source || '')
  const pattern = new RegExp(`${AI_SUPPLEMENT_START}[\\s\\S]*?${AI_SUPPLEMENT_END}`, 'g')
  return text.replace(pattern, '').trimEnd()
}

export function buildAiSupplementBlock(markdown, sceneModeValue) {
  const sceneLabelText = sceneModeValue === 'diary' ? '日记场景' : '学习场景'
  return [
    '---',
    '',
    AI_SUPPLEMENT_START,
    '### 智能伴写小助手为您补充：',
    `> 场景：${sceneLabelText}`,
    '',
    String(markdown || '').trim(),
    AI_SUPPLEMENT_END,
  ].join('\n')
}

export function stripExistingRagLinkBlock(source) {
  const text = String(source || '')
  const pattern = new RegExp(`${RAG_LINK_BLOCK_START}[\\s\\S]*?${RAG_LINK_BLOCK_END}`, 'g')
  return text.replace(pattern, '').trimEnd()
}

export function buildRagLinkBlock(relatedNotes) {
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

export function clearPendingSupplement() {
  pendingSupplement.value = null
}

export function clearRagRecommendResult() {
  ragRecommendedNotes.value = []
  ragRecommendText.value = '尚未推荐'
  ragLinkConfirmVisible.value = false
}

export async function recommendRelatedNotes() {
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

export function rejectBuildRagLinks() {
  ragLinkConfirmVisible.value = false
}

export async function confirmBuildRagLinks() {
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

export function confirmKeepSupplement() {
  if (!pendingSupplement.value) {
    return
  }
  pendingSupplement.value = null
  chatStatus.value = '已保留 AI 补充（记得手动保存）'
}

export async function discardSupplement() {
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

registerPostNoteOpenHook(async () => {
  clearPendingSupplement()
  clearRagRecommendResult()
})

registerPostNoteDeleteHook(() => {
  clearPendingSupplement()
  clearRagRecommendResult()
})

registerPostLogoutHook(() => {
  clearPendingSupplement()
  clearRagRecommendResult()
})
