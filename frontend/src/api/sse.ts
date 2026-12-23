import { ApiError, getToken, type ChatRequest } from './client'

export interface SSEEvent {
  event: string
  data: any
}

export function parseSSEBlocks(buffer: string): { events: SSEEvent[]; rest: string } {
  const normalized = buffer.replace(/\r\n/g, '\n')
  const parts = normalized.split('\n\n')
  const rest = parts.pop() ?? ''
  const events: SSEEvent[] = []
  for (const block of parts) {
    if (!block.trim()) continue
    let event = 'message'
    const dataLines: string[] = []
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
    }
    if (!dataLines.length) continue
    try {
      events.push({ event, data: JSON.parse(dataLines.join('\n')) })
    } catch {
      /* skip malformed */
    }
  }
  return { events, rest }
}

export async function streamChat(
  body: ChatRequest,
  onEvent: (event: string, data: any) => void,
  signal?: AbortSignal,
): Promise<void> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
    signal,
  })
  if (!res.ok) {
    let detail = `请求失败（${res.status}）`
    try {
      const data = await res.json()
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail)
  }
  if (!res.body) throw new ApiError(0, '浏览器不支持流式响应')
  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parsed = parseSSEBlocks(buffer)
    buffer = parsed.rest
    for (const ev of parsed.events) onEvent(ev.event, ev.data)
  }
  buffer += decoder.decode()
  const tail = parseSSEBlocks(buffer + '\n\n')
  for (const ev of tail.events) onEvent(ev.event, ev.data)
}
