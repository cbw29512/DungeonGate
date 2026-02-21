const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

export function getApiBase() {
  return API_BASE
}

export function getToken() {
  return localStorage.getItem('dg_token') || ''
}

export function setToken(t) {
  if (t) localStorage.setItem('dg_token', t)
  else localStorage.removeItem('dg_token')
}

export async function api(path, opts = {}) {
  const headers = new Headers(opts.headers || {})
  headers.set('Content-Type', 'application/json')

  const token = getToken()
  if (token) headers.set('Authorization', 'Bearer ' + token)

  const res = await fetch(API_BASE + path, { ...opts, headers })
  const text = await res.text()
  let body = null
  try { body = text ? JSON.parse(text) : null } catch { body = { raw: text } }

  if (!res.ok) {
    const msg = body?.detail || body?.message || ('HTTP ' + res.status)
    throw new Error(msg)
  }
  return body
}