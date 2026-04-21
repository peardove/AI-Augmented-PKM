import { nextTick, ref, watch } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import Vditor from 'vditor'

import { uiTheme } from './useLayout'
import {
  contentInput,
  noteSearchKeyword,
  notes,
  openNote,
  runNoteSearchDebounced,
  saveText,
} from './useNotes'

marked.setOptions({
  gfm: true,
  breaks: true,
})

export const editorTextareaRef = ref(null)
export const editorPreviewRef = ref(null)
export const vditorEditorRef = ref(null)
export const editorViewMode = ref('split')

let vditorEditor = null
let syncingFromVditor = false

export function isVditorActive() {
  return !!vditorEditor
}

export function toWikiMarkdown(source) {
  return source.replace(/\[\[([^\[\]\n]+?)\]\]/g, (_, rawTitle) => {
    const title = String(rawTitle || '').trim()
    if (!title) {
      return _
    }
    return `[${title}](note://${encodeURIComponent(title)})`
  })
}

export function renderMarkdown(raw, enableWikiLinks = false) {
  const source = String(raw || '')
  const markdown = enableWikiLinks ? toWikiMarkdown(source) : source
  let unsafeHtml = marked.parse(markdown)
  if (enableWikiLinks) {
    unsafeHtml = unsafeHtml.replace(/href="note:\/\/([^"]+)"/g, 'href="#" data-note-link="$1"')
  }
  return DOMPurify.sanitize(unsafeHtml)
}

export async function refreshEditorPreview() {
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

export async function ensureVditorEditor() {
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

export function destroyVditorEditor() {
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

export function autoResizeEditorTextarea() {
  const el = editorTextareaRef.value
  if (!el) {
    return
  }
  el.style.height = 'auto'
  const nextHeight = Math.max(260, el.scrollHeight)
  el.style.height = `${nextHeight}px`
}

export async function handleEditorPreviewClick(event) {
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

watch(uiTheme, async () => {
  if (vditorEditor && editorViewMode.value !== 'preview') {
    destroyVditorEditor()
    await nextTick()
    await ensureVditorEditor()
  }
  await refreshEditorPreview()
})
