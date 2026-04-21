import { nextTick, ref } from 'vue'

import { apiFetch } from '../api/http'
import {
  activeNoteId,
  contentInput,
  registerPostNoteDeleteHook,
  registerPostNoteOpenHook,
  saveText,
  titleInput,
} from './useNotes'
import { registerPostLogoutHook } from './useAuth'
import {
  autoResizeEditorTextarea,
  editorTextareaRef,
  editorViewMode,
  isVditorActive,
} from './useEditor'

export const proofreadExpanded = ref(false)
export const proofreadStatus = ref('未检测')
export const proofreading = ref(false)
export const typoIssues = ref([])
export const grammarIssues = ref([])

export function clearTypoIssues() {
  typoIssues.value = []
  grammarIssues.value = []
  proofreadStatus.value = '未检测'
}

function clampNumber(value, min, max) {
  if (value < min) return min
  if (value > max) return max
  return value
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
  el.scrollTop = clampNumber(targetTop, 0, maxScroll)
}

export async function locateTypoIssue(issue) {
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
    if (isVditorActive()) {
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

export function removeTypoIssue(issueId) {
  typoIssues.value = typoIssues.value.filter((item) => item.id !== issueId)
  if (typoIssues.value.length === 0) {
    proofreadStatus.value = '当前列表已处理完'
  }
}

export function ignoreTypoIssue(issue) {
  removeTypoIssue(issue.id)
}

export function removeGrammarIssue(issueId) {
  grammarIssues.value = grammarIssues.value.filter((item) => item.id !== issueId)
  if (grammarIssues.value.length === 0) {
    proofreadStatus.value = '当前病句列表已处理完'
  }
}

export function ignoreGrammarIssue(issue) {
  removeGrammarIssue(issue.id)
}

export async function applyTypoIssue(issue) {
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

export async function locateGrammarIssue(issue) {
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
    if (isVditorActive()) {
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

export async function applyGrammarIssue(issue) {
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

export async function runTypoProofread() {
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

export async function runGrammarProofread() {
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

registerPostNoteOpenHook(async () => {
  clearTypoIssues()
})

registerPostNoteDeleteHook(async () => {
  clearTypoIssues()
})

registerPostLogoutHook(async () => {
  clearTypoIssues()
})
