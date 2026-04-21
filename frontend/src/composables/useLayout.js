import { ref, watch } from 'vue'

export const uiTheme = ref(localStorage.getItem('pkm_theme') || 'dark')

export function applyThemeToDocument() {
  if (typeof document === 'undefined') {
    return
  }
  document.documentElement.setAttribute('data-theme', uiTheme.value)
}

export function toggleTheme() {
  uiTheme.value = uiTheme.value === 'dark' ? 'light' : 'dark'
}

watch(
  uiTheme,
  () => {
    localStorage.setItem('pkm_theme', uiTheme.value)
    applyThemeToDocument()
  },
  { immediate: true }
)

export const DEFAULT_LEFT_PANE = 288
export const DEFAULT_RIGHT_PANE = 384
export const MIN_LEFT_PANE = 220
export const MIN_RIGHT_PANE = 320
export const MIN_CENTER_PANE = 420

export const leftPaneWidth = ref(DEFAULT_LEFT_PANE)
export const rightPaneWidth = ref(DEFAULT_RIGHT_PANE)
export const leftPaneCollapsed = ref(false)
export const rightPaneCollapsed = ref(false)
export const lastLeftPaneWidth = ref(DEFAULT_LEFT_PANE)
export const lastRightPaneWidth = ref(DEFAULT_RIGHT_PANE)
export const draggingSide = ref(null)

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

function viewportWidth() {
  return window.innerWidth || document.documentElement.clientWidth || 1280
}

function handleResize(event) {
  if (!draggingSide.value) {
    return
  }

  const vw = viewportWidth()
  const maxLeftByHalf = Math.floor(vw * 0.5)
  const maxRightByHalf = Math.floor(vw * 0.5)
  const maxLeftByCenter = vw - rightPaneWidth.value - MIN_CENTER_PANE
  const maxRightByCenter = vw - leftPaneWidth.value - MIN_CENTER_PANE
  const maxLeft = Math.max(MIN_LEFT_PANE, Math.min(maxLeftByHalf, maxLeftByCenter))
  const maxRight = Math.max(MIN_RIGHT_PANE, Math.min(maxRightByHalf, maxRightByCenter))

  if (draggingSide.value === 'left') {
    leftPaneWidth.value = clamp(event.clientX, MIN_LEFT_PANE, maxLeft)
    return
  }

  const desiredRight = vw - event.clientX
  rightPaneWidth.value = clamp(desiredRight, MIN_RIGHT_PANE, maxRight)
}

export function beginResize(side, event) {
  if ((side === 'left' && leftPaneCollapsed.value) || (side === 'right' && rightPaneCollapsed.value)) {
    return
  }
  event.preventDefault()
  draggingSide.value = side
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleResize)
  window.addEventListener('mouseup', endResize)
}

export function endResize() {
  draggingSide.value = null
  document.body.style.userSelect = ''
  window.removeEventListener('mousemove', handleResize)
  window.removeEventListener('mouseup', endResize)
}

export function resetPaneWidth(side) {
  if (side === 'left') {
    leftPaneCollapsed.value = false
    leftPaneWidth.value = DEFAULT_LEFT_PANE
    lastLeftPaneWidth.value = DEFAULT_LEFT_PANE
    return
  }
  if (side === 'right') {
    rightPaneCollapsed.value = false
    rightPaneWidth.value = DEFAULT_RIGHT_PANE
    lastRightPaneWidth.value = DEFAULT_RIGHT_PANE
  }
}

export function toggleLeftPane() {
  if (leftPaneCollapsed.value) {
    leftPaneCollapsed.value = false
    const vw = viewportWidth()
    const otherRight = rightPaneCollapsed.value ? 0 : rightPaneWidth.value
    const maxLeft = Math.max(MIN_LEFT_PANE, vw - otherRight - MIN_CENTER_PANE)
    leftPaneWidth.value = clamp(lastLeftPaneWidth.value || DEFAULT_LEFT_PANE, MIN_LEFT_PANE, maxLeft)
    return
  }
  endResize()
  lastLeftPaneWidth.value = leftPaneWidth.value
  leftPaneCollapsed.value = true
}

export function toggleRightPane() {
  if (rightPaneCollapsed.value) {
    rightPaneCollapsed.value = false
    const vw = viewportWidth()
    const otherLeft = leftPaneCollapsed.value ? 0 : leftPaneWidth.value
    const maxRight = Math.max(MIN_RIGHT_PANE, vw - otherLeft - MIN_CENTER_PANE)
    rightPaneWidth.value = clamp(lastRightPaneWidth.value || DEFAULT_RIGHT_PANE, MIN_RIGHT_PANE, maxRight)
    return
  }
  endResize()
  lastRightPaneWidth.value = rightPaneWidth.value
  rightPaneCollapsed.value = true
}
