import { ref } from 'vue'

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
