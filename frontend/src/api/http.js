import { ref } from 'vue'

export const apiBase = 'http://127.0.0.1:8001'

export const authToken = ref(localStorage.getItem('pkm_token') || '')

const unauthorizedHandlers = new Set()

export function registerUnauthorizedHandler(handler) {
  if (typeof handler !== 'function') {
    return () => {}
  }
  unauthorizedHandlers.add(handler)
  return () => {
    unauthorizedHandlers.delete(handler)
  }
}

export function authHeaders(extraHeaders = {}) {
  const headers = { ...extraHeaders }
  if (authToken.value) {
    headers.Authorization = `Bearer ${authToken.value}`
  }
  return headers
}

export async function apiFetch(path, options = {}) {
  const nextOptions = { ...options }
  nextOptions.headers = authHeaders(options.headers || {})
  const response = await fetch(`${apiBase}${path}`, nextOptions)
  if (response.status === 401) {
    authToken.value = ''
    localStorage.removeItem('pkm_token')
    unauthorizedHandlers.forEach((handler) => {
      try {
        handler()
      } catch (err) {
        console.error('[api] unauthorized handler failed:', err)
      }
    })
  }
  return response
}
