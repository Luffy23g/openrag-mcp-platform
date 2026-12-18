const BASE = '/api/v1'
const TOKEN_KEY = 'openrag_token'

export type Source = {
  n: number
  filename: string
  doc_id: string
  chunk_index: number
  distance: number
}
export type Answer = {
  answer: string
  grounded: boolean
  model: string | null
  sources: Source[]
}
export type Doc = { doc_id: string; filename: string; chunks: number; created_at: string }
export type User = { id: number; username: string }

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// sessionStorage: the login ends when the tab closes.
export const getToken = () => sessionStorage.getItem(TOKEN_KEY)
export const setToken = (token: string | null) => {
  if (token) sessionStorage.setItem(TOKEN_KEY, token)
  else sessionStorage.removeItem(TOKEN_KEY)
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let res: Response
  try {
    res = await fetch(BASE + path, { ...init, headers })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is uvicorn running?')
  }

  if (!res.ok) {
    let detail = res.statusText || `Error ${res.status}`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (Array.isArray(body.detail)) {
        detail = body.detail.map((d: { msg?: string }) => d.msg ?? 'Invalid value').join('; ')
      }
    } catch {
      /* keep the status text */
    }
    if (res.status === 401 && token) {
      setToken(null) // expired or invalid token: send the user back to the login screen
      window.dispatchEvent(new Event('openrag:logout'))
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export async function register(username: string, password: string) {
  return request<User>('/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
}

export async function login(username: string, password: string) {
  const data = await request<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: new URLSearchParams({ username, password }),
  })
  setToken(data.access_token)
}

export const me = () => request<User>('/auth/me')
export const listDocs = () => request<Doc[]>('/documents')
export const deleteDoc = (id: string) => request<{ deleted: string }>(`/documents/${id}`, { method: 'DELETE' })

export function uploadDoc(file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<{ doc_id: string; filename: string; chunks: number }>('/documents', {
    method: 'POST',
    body: form,
  })
}

export const ask = (question: string) =>
  request<Answer>('/documents/answer', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })