<script setup>
import { uiTheme } from '../composables/useLayout'
import {
  createFolder,
  deleteFolder,
  folderContextMenu,
  isFolderExpanded,
  openFolderContextMenu,
  renameFolder,
  toggleFolderExpanded,
} from '../composables/useFolders'
import {
  activeNoteId,
  createNote,
  createNoteInFolderByContext,
  displayedFolders,
  dragOverFolderId,
  dragOverNoteId,
  draggingNoteId,
  handleNoteDragEnd,
  handleNoteDragStart,
  loadingNotes,
  markDragOverFolder,
  markDragOverNote,
  noteSearchActive,
  noteSearchKeyword,
  noteSearchLoading,
  noteSearchMatchedIds,
  notes,
  notesInFolder,
  openNote,
  reorderNoteTo,
  uncategorizedNotes,
} from '../composables/useNotes'
import { openGraph } from '../composables/useGraph'
</script>

<template>
  <div>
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
  </div>
</template>
