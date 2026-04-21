import { nextTick, ref } from 'vue'
import * as echarts from 'echarts'

import { apiFetch } from '../api/http'
import { openNote } from './useNotes'

export const graphVisible = ref(false)
export const graphLoading = ref(false)
export const graphNodes = ref([])
export const graphEdges = ref([])
export const graphContainerRef = ref(null)

let graphChart = null

export function disposeGraphChart() {
  if (graphChart) {
    try {
      graphChart.dispose()
    } catch {
      // ignore
    }
    graphChart = null
  }
}

export function closeGraph() {
  graphVisible.value = false
  disposeGraphChart()
}

export function initGraphChart() {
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

export async function openGraph() {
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
    if (graphNodes.value.length === 0) {
      return
    }
    initGraphChart()
  }
}
