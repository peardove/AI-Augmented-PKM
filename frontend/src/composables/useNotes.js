import { ref } from 'vue'
import { apiFetch } from '../api/http'
import {
  closeFolderContextMenu,
  folderContextMenu,
  folders,
} from './useFolders'

export const notes = ref([])
export const activeNoteId = ref(null)
export const noteFolderId = ref(null)
export const loadingNotes = ref(false)

export const titleInput = ref('')
export const contentInput = ref('')
export const saveText = ref('未保存')

export const noteSearchKeyword = ref('')
export const noteSearchLoading = ref(false)
export const noteSearchMatchedIds = ref(new Set())
export const noteContentSearchCache = ref({})

export const outgoingLinks = ref([])
export const incomingLinks = ref([])

export const draggingNoteId = ref(null)
export const dragOverFolderId = ref(null)
export const dragOverNoteId = ref(null)

let noteSearchTimer = null
let noteSearchSeq = 0

const postNoteOpenHooks = new Set()
const postNoteDeleteHooks = new Set()

export function registerPostNoteOpenHook(fn) {
  if (typeof fn !== 'function') return () => {}
  postNoteOpenHooks.add(fn)
  return () => postNoteOpenHooks.delete(fn)
}

export function registerPostNoteDeleteHook(fn) {
  if (typeof fn !== 'function') return () => {}
  postNoteDeleteHooks.add(fn)
  return () => postNoteDeleteHooks.delete(fn)
}

async function runPostNoteOpenHooks(note) {
  for (const hook of postNoteOpenHooks) {
    try {
      await hook(note)
    } catch (err) {
      console.error('[useNotes] post-open hook failed:', err)
    }
  }
}

async function runPostNoteDeleteHooks() {
  for (const hook of postNoteDeleteHooks) {
    try {
      await hook()
    } catch (err) {
      console.error('[useNotes] post-delete hook failed:', err)
    }
  }
}

export function noteSearchActive() {
  return !!String(noteSearchKeyword.value || '').trim()
}

export function noteMatchesSearch(item) {
  if (!noteSearchActive()) {
    return true
  }
  return noteSearchMatchedIds.value.has(item.note_id)
}

export function displayedFolders() {
  if (!noteSearchActive()) {
    return folders.value
  }
  return folders.value.filter((folder) => notesInFolder(folder.folder_id).length > 0)
}

export function notesInFolder(folderId, applySearch = true) {
  return notes.value.filter(
    (item) => Number(item.folder_id || 0) === Number(folderId) && (!applySearch || noteMatchesSearch(item))
  )
}

export function uncategorizedNotes(applySearch = true) {
  return notes.value.filter((item) => item.folder_id == null && (!applySearch || noteMatchesSearch(item)))
}

export function runNoteSearchDebounced() {
  if (noteSearchTimer) {
    clearTimeout(noteSearchTimer)
  }
  noteSearchTimer = setTimeout(() => {
    executeNoteSearch()
  }, 250)
}

export function cancelNoteSearchTimer() {
  if (noteSearchTimer) {
    clearTimeout(noteSearchTimer)
    noteSearchTimer = null
  }
}

export async function executeNoteSearch() {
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

export function handleNoteDragStart(note, event) {
  draggingNoteId.value = note.note_id
  if (event?.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('text/plain', String(note.note_id))
  }
}

export function handleNoteDragEnd() {
  draggingNoteId.value = null
  dragOverFolderId.value = null
  dragOverNoteId.value = null
}

export function markDragOverFolder(folderId) {
  if (!draggingNoteId.value) {
    return
  }
  dragOverFolderId.value = folderId
  dragOverNoteId.value = null
}

export function markDragOverNote(folderId, noteId) {
  if (!draggingNoteId.value) {
    return
  }
  dragOverFolderId.value = folderId
  dragOverNoteId.value = noteId
}

export async function reorderNoteTo(targetFolderId, beforeNoteId = null) {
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
    if (activeNoteId.value === movingId) {
      await openNote(movingId)
    } else if (activeNoteId.value) {
      const activeExists = notes.value.some((item) => item.note_id === activeNoteId.value)
      if (!activeExists) {
        activeNoteId.value = null
      }
    }
  } catch (error) {
    saveText.value = `拖拽排序失败：${error.message}`
  }
}

export async function loadNotes() {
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
      const savedId = Number(localStorage.getItem('pkm_active_note_id') || 0)
      const targetId = savedId && validIds.has(savedId) ? savedId : notes.value[0].note_id
      await openNote(targetId)
    }
  } catch (error) {
    console.error(error)
  } finally {
    loadingNotes.value = false
  }
}

export async function openNote(noteId) {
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
    try {
      localStorage.setItem('pkm_active_note_id', String(note.note_id))
    } catch {}
    await runPostNoteOpenHooks(note)
    await loadNoteLinks(note.note_id)
  } catch (error) {
    saveText.value = `加载失败：${error.message}`
  }
}

export async function createNote(targetFolderId = undefined) {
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
    const note = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(note.detail || `HTTP ${res.status}`)
    }
    await loadNotes()
    await openNote(note.note_id)
  } catch (error) {
    saveText.value = `新建失败：${error.message}`
  }
}

export async function createNoteInFolderByContext() {
  if (!folderContextMenu.value.folderId) {
    return
  }
  const folderId = folderContextMenu.value.folderId
  closeFolderContextMenu()
  await createNote(folderId)
}

export async function saveCurrentNote() {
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
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    if (data.title) {
      titleInput.value = data.title
    }
    saveText.value = '保存成功'
    await loadNoteLinks(activeNoteId.value)
    await loadNotes()
  } catch (error) {
    saveText.value = `保存失败：${error.message}`
  }
}

export async function deleteCurrentNote() {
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
    try {
      localStorage.removeItem('pkm_active_note_id')
    } catch {}
    await runPostNoteDeleteHooks()
    saveText.value = '删除成功'
    await loadNotes()
  } catch (error) {
    saveText.value = `删除失败：${error.message}`
  }
}

export async function loadNoteLinks(noteId) {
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
