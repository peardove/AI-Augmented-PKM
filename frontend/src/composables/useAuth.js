import { ref } from 'vue'
import {
  apiBase,
  apiFetch,
  authToken,
  registerUnauthorizedHandler,
} from '../api/http'

export const authUser = ref(null)
export const authMode = ref('login')
export const authUsername = ref('')
export const authNickname = ref('')
export const authPassword = ref('')
export const userMenuOpen = ref(false)
export const authStatus = ref('')
export const authError = ref('')
export const healthText = ref('检测中...')
export const dbText = ref('未检测')

const postLoginHooks = new Set()
const postLogoutHooks = new Set()

export function registerPostLoginHook(fn) {
  if (typeof fn !== 'function') return () => {}
  postLoginHooks.add(fn)
  return () => postLoginHooks.delete(fn)
}

export function registerPostLogoutHook(fn) {
  if (typeof fn !== 'function') return () => {}
  postLogoutHooks.add(fn)
  return () => postLogoutHooks.delete(fn)
}

async function runHooks(hooks) {
  for (const hook of hooks) {
    try {
      await hook()
    } catch (err) {
      console.error('[useAuth] hook failed:', err)
    }
  }
}

registerUnauthorizedHandler(() => {
  authUser.value = null
  authStatus.value = '登录已失效，请重新登录'
})

export async function checkHealth() {
  try {
    const res = await apiFetch('/api/health')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json()
    healthText.value = data.ok ? '后端在线' : '后端返回异常'
  } catch (error) {
    healthText.value = `后端不可用：${error.message}`
  }
}

export async function checkDb() {
  dbText.value = '检测中...'
  try {
    const res = await apiFetch('/api/db/ping')
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`)
    }
    const data = await res.json()
    dbText.value = data.ok ? '数据库连接正常' : '数据库返回异常'
  } catch (error) {
    dbText.value = `数据库不可用：${error.message}`
  }
}

export async function loadCurrentUser() {
  if (!authToken.value) {
    return
  }
  try {
    const res = await apiFetch('/api/auth/me')
    if (!res.ok) {
      return
    }
    authUser.value = await res.json()
    const displayName = authUser.value.nickname || authUser.value.username
    authStatus.value = `已登录：${displayName}`
  } catch (error) {
    authStatus.value = `读取登录态失败：${error.message}`
  }
}

export async function submitAuth() {
  const username = authUsername.value.trim()
  const nickname = authNickname.value.trim()
  const password = authPassword.value.trim()
  authError.value = ''
  if (!username || !password) {
    authError.value = '请输入用户名和密码'
    return
  }
  const endpoint = authMode.value === 'register' ? '/api/auth/register' : '/api/auth/login'
  try {
    const res = await fetch(`${apiBase}${endpoint}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        username,
        password,
        nickname: authMode.value === 'register' ? nickname : '',
      }),
    })
    let data = {}
    try {
      data = await res.json()
    } catch {
      data = {}
    }
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    authToken.value = data.token
    authUser.value = data.user
    localStorage.setItem('pkm_token', data.token)
    authPassword.value = ''
    authNickname.value = ''
    userMenuOpen.value = false
    authStatus.value = authMode.value === 'register' ? '注册并登录成功' : '登录成功'
    await runHooks(postLoginHooks)
  } catch (error) {
    authError.value = `认证失败：${error.message}`
  }
}

export async function logout() {
  authToken.value = ''
  authUser.value = null
  userMenuOpen.value = false
  localStorage.removeItem('pkm_token')
  authStatus.value = '已退出登录'
  authError.value = ''
  await runHooks(postLogoutHooks)
}

export async function changePassword() {
  if (!authUser.value) {
    return
  }
  const oldPassword = window.prompt('请输入旧密码')
  if (oldPassword === null) {
    return
  }
  const newPassword = window.prompt('请输入新密码（8-64位，需含字母和数字）')
  if (newPassword === null) {
    return
  }
  try {
    const res = await apiFetch('/api/auth/change-password', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        old_password: oldPassword,
        new_password: newPassword,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    userMenuOpen.value = false
    authStatus.value = '密码修改成功'
    window.alert('密码修改成功')
  } catch (error) {
    authError.value = `改密失败：${error.message}`
    authStatus.value = `改密失败：${error.message}`
    window.alert(`改密失败：${error.message}`)
  }
}

export async function changeNickname() {
  if (!authUser.value) {
    return
  }
  const currentName = String(authUser.value.nickname || authUser.value.username || '').trim()
  const nextName = window.prompt('请输入新昵称（最多24字）', currentName)
  if (nextName === null) {
    return
  }
  const nickname = nextName.trim()
  if (!nickname) {
    authError.value = '昵称不能为空'
    return
  }
  try {
    const res = await apiFetch('/api/auth/change-nickname', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        nickname,
      }),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`)
    }
    authUser.value = data.user || authUser.value
    userMenuOpen.value = false
    const displayName = authUser.value.nickname || authUser.value.username
    authStatus.value = `昵称已更新：${displayName}`
    window.alert(`昵称已更新为：${displayName}`)
  } catch (error) {
    authError.value = `改昵称失败：${error.message}`
    authStatus.value = `改昵称失败：${error.message}`
    window.alert(`改昵称失败：${error.message}`)
  }
}

export function currentDisplayName() {
  if (!authUser.value) {
    return '访客'
  }
  return String(authUser.value.nickname || authUser.value.username || '用户')
}

export function currentAvatarText() {
  const name = currentDisplayName().trim()
  if (!name) {
    return 'U'
  }
  return name.slice(0, 1).toUpperCase()
}

export function toggleUserMenu() {
  userMenuOpen.value = !userMenuOpen.value
}

export function toggleAuthMode() {
  authMode.value = authMode.value === 'login' ? 'register' : 'login'
  authError.value = ''
}
