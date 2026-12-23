export interface User {
  id: number
  username: string
}

export interface TokenResponse {
  token: string
  user: User
}

export interface Conversation {
  id: number
  title: string
  model: string
  updated_at: string
}

export interface Citation {
  type: string
  url_citation: { url: string; title: string; start_index: number; end_index: number }
}

export interface SearchCall {
  index: number
  id: string
  type?: string
  kind?: string
  action?: { type: string; queries?: string[]; url?: string }
  status?: string
  sources?: Array<{ url: string; title: string; snippet?: string; site_name?: string }>
  page?: { url: string; title: string }
}

export interface Message {
  id: number
  role: 'user' | 'assistant'
  content: string
  reasoning_content?: string | null
  annotations?: Citation[] | null
  server_tool_calls?: Array<{ index: number; reasoning_content?: string; calls: SearchCall[] }> | null
  model?: string | null
  created_at: string
}

export interface ChatRequest {
  conversation_id: number
  content: string
  model: string
  thinking: boolean
  web_search: boolean
}

export const MODELS = [
  { value: 'deepseek-flash', label: 'DeepSeek-V4.1-Flash' },
  { value: 'deepseek-v4-pro', label: 'DeepSeek-V4-Pro' },
]

const TOKEN_KEY = 'deepseek_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json()
    if (typeof data.detail === 'string') return data.detail
    if (Array.isArray(data.detail)) return data.detail.map((d: { msg: string }) => d.msg).join('；')
  } catch {
    /* ignore */
  }
  return `请求失败（${res.status}）`
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(path, { ...options, headers })
  if (!res.ok) throw new ApiError(res.status, await parseError(res))
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export function register(username: string, password: string): Promise<TokenResponse> {
  return api<TokenResponse>('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function login(username: string, password: string): Promise<TokenResponse> {
  return api<TokenResponse>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function fetchMe(): Promise<User> {
  return api<User>('/api/auth/me')
}

export function listConversations(): Promise<Conversation[]> {
  return api<Conversation[]>('/api/conversations')
}

export function createConversation(): Promise<Conversation> {
  return api<Conversation>('/api/conversations', { method: 'POST', body: JSON.stringify({}) })
}

export function updateConversation(id: number, patch: { title?: string; model?: string }): Promise<Conversation> {
  return api<Conversation>(`/api/conversations/${id}`, { method: 'PATCH', body: JSON.stringify(patch) })
}

export function deleteConversation(id: number): Promise<void> {
  return api<void>(`/api/conversations/${id}`, { method: 'DELETE' })
}

export function listMessages(id: number): Promise<Message[]> {
  return api<Message[]>(`/api/conversations/${id}/messages`)
}
