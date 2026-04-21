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
