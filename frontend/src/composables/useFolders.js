import { ref } from 'vue'
import { apiFetch } from '../api/http'
import { authUser } from './useAuth'

export const folders = ref([])
export const expandedFolders = ref({})
export const folderContextMenu = ref({
  visible: false,
  x: 0,
  y: 0,
  folderId: null,
  folderName: '',
})

export const folderStatus = ref('')

const postFolderDeleteHooks = new Set()

export function registerPostFolderDeleteHook(fn) {
  if (typeof fn !== 'function') return () => {}
  postFolderDeleteHooks.add(fn)
  return () => postFolderDeleteHooks.delete(fn)
}

async function runPostFolderDeleteHooks(folder) {
  for (const hook of postFolderDeleteHooks) {
    try {
      await hook(folder)
    } catch (err) {
      console.error('[useFolders] post-delete hook failed:', err)
    }
  }
}

export function closeFolderContextMenu() {
  folderContextMenu.value.visible = false
}

export function openFolderContextMenu(event, folder) {
  folderContextMenu.value = {
    visible: true,
    x: event.clientX,
    y: event.clientY,
    folderId: folder.folder_id,
    folderName: folder.folder_name || '',
  }
}

export function isFolderExpanded(folderId) {
  return expandedFolders.value[folderId] !== false
}

export function toggleFolderExpanded(folderId) {
  expandedFolders.value[folderId] = !isFolderExpanded(folderId)
}

export async function loadFolders() {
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

export async function createFolder() {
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
    folderStatus.value = `已创建文件夹：${data.folder_name || folderName}`
  } catch (error) {
    folderStatus.value = `创建文件夹失败：${error.message}`
  }
}

export async function renameFolder(folder) {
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
    folderStatus.value = `已重命名文件夹：${data.folder_name || folderName}`
  } catch (error) {
    folderStatus.value = `重命名文件夹失败：${error.message}`
  }
}

export async function deleteFolder(folder) {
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
    await loadFolders()
    await runPostFolderDeleteHooks(folder)
    folderStatus.value = '文件夹删除成功'
  } catch (error) {
    folderStatus.value = `删除文件夹失败：${error.message}`
  }
}
