<script setup>
import { uiTheme } from '../composables/useLayout'
import { createFolder, folders } from '../composables/useFolders'
import {
  activeNoteId,
  contentInput,
  deleteCurrentNote,
  incomingLinks,
  noteFolderId,
  openNote,
  outgoingLinks,
  saveCurrentNote,
  saveText,
  titleInput,
} from '../composables/useNotes'
import {
  editorPreviewRef,
  editorViewMode,
  handleEditorPreviewClick,
  vditorEditorRef,
} from '../composables/useEditor'
import {
  confirmBuildRagLinks,
  ragLinkConfirmVisible,
  ragRecommendText,
  ragRecommendedNotes,
  ragRecommending,
  recommendRelatedNotes,
  rejectBuildRagLinks,
} from '../composables/useAugment'
</script>

<template>
  <div>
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
  </div>
</template>
