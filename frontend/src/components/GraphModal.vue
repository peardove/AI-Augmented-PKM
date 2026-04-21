<script setup>
import {
  closeGraph,
  graphContainerRef,
  graphLoading,
  graphNodes,
  graphVisible,
} from '../composables/useGraph'
</script>

<template>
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
</template>
