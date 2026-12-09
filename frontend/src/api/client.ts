export type User = {
  id: string
  full_name: string
  email: string
  avatar: string | null
}

export type Project = {
  id: string
  name: string
  description: string | null
  project_type: string
  status: string
  created_at: string
  updated_at: string
}

export type Asset = {
  id: string
  project_id: string | null
  filename: string
  original_filename: string
  file_type: string
  mime_type: string
  file_size: number
  asset_metadata: Record<string, unknown>
  created_at: string
}

export type GenerationJob = {
  id: string
  project_id: string | null
  job_type: string
  provider: string
  input_data: Record<string, unknown>
  output_data: Record<string, unknown>
  status: string
  progress: number
  error_message: string | null
  created_at: string
  completed_at: string | null
}

export type TimelineTrack = {
  id: string
  asset_id: string | null
  track_type: 'video' | 'audio' | 'image' | 'text' | 'caption'
  start_time: number
  duration: number
  position: number
  properties: Record<string, unknown>
}

export type Session = {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
}

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export const API_URL = import.meta.env.VITE_API_URL ?? '/api/v1'
const SESSION_KEY = 'aurixa-session'

export function readSession(): Session | null {
  const value = localStorage.getItem(SESSION_KEY)
  if (!value) return null
  try {
    return JSON.parse(value) as Session
  } catch {
    localStorage.removeItem(SESSION_KEY)
    return null
  }
}

export function saveSession(session: Session) {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export function clearSession() {
  localStorage.removeItem(SESSION_KEY)
}

async function decodeError(response: Response) {
  const body: unknown = await response.json().catch(() => null)
  if (typeof body === 'object' && body !== null && 'detail' in body) {
    const detail = body.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          if (typeof item !== 'object' || item === null) return ''
          const message = 'msg' in item && typeof item.msg === 'string' ? item.msg : ''
          const location = 'loc' in item && Array.isArray(item.loc) ? item.loc.join('.') : ''
          return location ? `${location}: ${message}` : message
        })
        .filter(Boolean)
        .join('; ') || `Request failed (${response.status})`
    }
  }
  return `Request failed (${response.status})`
}

async function refreshSession(session: Session): Promise<Session | null> {
  const response = await fetch(`${API_URL}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: session.refresh_token }),
  })
  if (!response.ok) return null
  const refreshed = (await response.json()) as Session
  saveSession(refreshed)
  return refreshed
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<T> {
  const session = readSession()
  const headers = new Headers(init.headers)
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (session?.access_token) headers.set('Authorization', `Bearer ${session.access_token}`)

  const response = await fetch(`${API_URL}${path}`, { ...init, headers })
  if (response.status === 401 && retry && session && !path.startsWith('/auth/')) {
    const refreshed = await refreshSession(session)
    if (!refreshed) {
      clearSession()
      window.dispatchEvent(new Event('aurixa:session-expired'))
      throw new ApiError('Your session expired. Please sign in again.', 401)
    }
    return apiRequest<T>(path, init, false)
  }
  if (!response.ok) throw new ApiError(await decodeError(response), response.status)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export async function authenticate(
  mode: 'login' | 'register',
  values: { full_name?: string; email: string; password: string },
): Promise<Session & { user: User }> {
  const response = await fetch(`${API_URL}/auth/${mode === 'register' ? 'register' : 'login'}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(values),
  })
  if (!response.ok) throw new ApiError(await decodeError(response), response.status)
  return (await response.json()) as Session & { user: User }
}

async function getAssetBlob(assetId: string, action: 'download' | 'preview'): Promise<Blob> {
  const session = readSession()
  if (!session) throw new ApiError('Sign in to access this file.', 401)
  let token = session.access_token
  let response = await fetch(`${API_URL}/assets/${assetId}/${action}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  if (response.status === 401) {
    const refreshed = await refreshSession(session)
    if (!refreshed) {
      clearSession()
      window.dispatchEvent(new Event('aurixa:session-expired'))
      throw new ApiError('Your session expired. Please sign in again.', 401)
    }
    token = refreshed.access_token
    response = await fetch(`${API_URL}/assets/${assetId}/${action}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
  }
  if (!response.ok) throw new ApiError(await decodeError(response), response.status)
  return response.blob()
}

export function downloadAssetBlob(assetId: string): Promise<Blob> {
  return getAssetBlob(assetId, 'download')
}

export function previewAssetBlob(assetId: string): Promise<Blob> {
  return getAssetBlob(assetId, 'preview')
}
