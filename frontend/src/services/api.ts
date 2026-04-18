/**
 * 与后端 Phase 3/4 契约一致：REST + SSE（`data:` JSON，`{ type, payload? }`）。
 * 开发环境通过 Vite proxy 访问 `/api`。
 */

import type {
  ChatStreamRequest,
  Message,
  MessagesListResponse,
  Session,
  SessionsListResponse,
  SSEEnvelope,
} from '../types'

const JSON_HEADERS = { 'Content-Type': 'application/json; charset=utf-8' }

async function parseJson<T>(res: Response): Promise<T> {
  const text = await res.text()
  if (!res.ok) {
    let detail = text || res.statusText
    try {
      const j = JSON.parse(text) as { detail?: unknown }
      if (j?.detail !== undefined) detail = JSON.stringify(j.detail)
    } catch {
      /* ignore */
    }
    throw new Error(`${res.status} ${detail}`)
  }
  return text ? (JSON.parse(text) as T) : ({} as T)
}

/** 对幂等 GET 在 5xx / 网络错误时做有限次重试（SSE POST 不重试，避免重复写库） */
async function fetchWithRetry(
  input: RequestInfo,
  init: RequestInit = {},
  retries = 2,
): Promise<Response> {
  let last: unknown
  for (let i = 0; i <= retries; i++) {
    try {
      const res = await fetch(input, init)
      if (res.status >= 500 && res.status < 600 && i < retries) {
        await new Promise((r) => setTimeout(r, 350 * (i + 1)))
        continue
      }
      return res
    } catch (e) {
      last = e
      if (i < retries) await new Promise((r) => setTimeout(r, 350 * (i + 1)))
    }
  }
  throw last instanceof Error ? last : new Error(String(last))
}

/** GET /api/health */
export async function fetchHealth(): Promise<Record<string, unknown>> {
  const res = await fetchWithRetry('/api/health')
  return parseJson<Record<string, unknown>>(res)
}

/** GET /api/sessions */
export async function fetchSessions(): Promise<Session[]> {
  const res = await fetchWithRetry('/api/sessions')
  const data = await parseJson<SessionsListResponse>(res)
  return data.items ?? []
}

/** POST /api/sessions */
export async function createSessionApi(body: { title?: string | null } = {}): Promise<Session> {
  const res = await fetch('/api/sessions', {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify(body),
  })
  return parseJson<Session>(res)
}

/** PUT /api/sessions/{id} */
export async function updateSessionApi(sessionId: string, title: string): Promise<Session> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'PUT',
    headers: JSON_HEADERS,
    body: JSON.stringify({ title }),
  })
  return parseJson<Session>(res)
}

/** DELETE /api/sessions/{id} */
export async function deleteSessionApi(sessionId: string): Promise<void> {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  })
  if (res.status === 204) return
  await parseJson<unknown>(res)
}

/** GET /api/sessions/{id}/messages */
export async function fetchMessages(
  sessionId: string,
  params?: { limit?: number; before_id?: string },
): Promise<Message[]> {
  const sp = new URLSearchParams()
  if (params?.limit != null) sp.set('limit', String(params.limit))
  if (params?.before_id) sp.set('before_id', params.before_id)
  const q = sp.toString()
  const url =
    `/api/sessions/${encodeURIComponent(sessionId)}/messages` + (q ? `?${q}` : '')
  const res = await fetchWithRetry(url)
  const data = await parseJson<MessagesListResponse>(res)
  return data.items ?? []
}

/** POST /api/chat/{session_id}/stream */
export function postChatStream(
  sessionId: string,
  body: ChatStreamRequest,
  init?: RequestInit,
): Promise<Response> {
  return fetch(`/api/chat/${encodeURIComponent(sessionId)}/stream`, {
    method: 'POST',
    headers: JSON_HEADERS,
    body: JSON.stringify(body),
    ...init,
  })
}

/** 解析单行 `data: {...}` */
export function parseSseDataJson(line: string): SSEEnvelope | null {
  const s = line.trim()
  if (!s.startsWith('data:')) return null
  const jsonPart = s.slice(5).trim()
  if (!jsonPart) return null
  try {
    return JSON.parse(jsonPart) as SSEEnvelope
  } catch {
    return null
  }
}

export type ChatSseHandler = (event: SSEEnvelope) => void | Promise<void>

/**
 * 读取 SSE 响应体：规范化换行后按空行分帧，对每行尝试 `data:` JSON 解析。
 * 与 sse-starlette 默认 `data: <json>\\n\\n` 兼容。
 */
export async function consumeChatSseStream(
  response: Response,
  onEvent: ChatSseHandler,
): Promise<void> {
  const reader = response.body?.getReader()
  if (!reader) throw new Error('响应无 body，无法读取 SSE')
  const decoder = new TextDecoder()
  let buffer = ''

  const dispatchBlock = async (block: string) => {
    const lines = block.replace(/\r\n/g, '\n').split('\n')
    for (const line of lines) {
      const ev = parseSseDataJson(line)
      if (ev) await onEvent(ev)
    }
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    buffer = buffer.replace(/\r\n/g, '\n')
    while (buffer.includes('\n\n')) {
      const i = buffer.indexOf('\n\n')
      const block = buffer.slice(0, i)
      buffer = buffer.slice(i + 2)
      await dispatchBlock(block)
    }
  }
  buffer = buffer.replace(/\r\n/g, '\n')
  if (buffer.trim()) await dispatchBlock(buffer)
}
