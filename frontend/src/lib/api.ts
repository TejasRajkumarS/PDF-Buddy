import type {
  AppSettings,
  AuthSession,
  ChatMessage,
  Citation,
  Collection,
  Conversation,
  DocumentItem,
  Health,
  SettingsUpdate,
  Stats,
} from './types'

const API_BASE = '/api'

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type ValidationIssue = { msg?: string }

async function readError(response: Response): Promise<ApiError> {
  let detail = response.statusText || 'Request failed'
  try {
    const payload = (await response.json()) as { detail?: string | ValidationIssue[] }
    if (typeof payload.detail === 'string') {
      detail = payload.detail
    } else if (Array.isArray(payload.detail)) {
      detail = payload.detail.map((issue) => issue.msg ?? 'Invalid value').join(', ')
    }
  } catch {
    // keep status text
  }
  return new ApiError(detail, response.status)
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  const isFormData = typeof FormData !== 'undefined' && init?.body instanceof FormData
  if (init?.body && !isFormData && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers })
  } catch {
    throw new ApiError('Cannot reach the PDF Buddy API. Is the backend running?', 0)
  }

  if (!response.ok) {
    if (response.status === 401 && !path.startsWith('/auth/')) {
      window.dispatchEvent(new Event('pdfbuddy:unauthorized'))
    }
    throw await readError(response)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export interface ChatStreamHandlers {
  onSources?: (sources: Citation[]) => void
  onDelta?: (text: string) => void
  onDone?: (payload: { message: ChatMessage; title: string }) => void
  onError?: (payload: { message: string; detail?: string }) => void
}

export async function streamChatMessage(
  conversationId: string,
  content: string,
  handlers: ChatStreamHandlers,
  signal: AbortSignal,
): Promise<void> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}/conversations/${conversationId}/messages/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content }),
      signal,
    })
  } catch (error) {
    if (signal.aborted) return
    throw new ApiError(
      error instanceof Error && error.message.includes('fetch')
        ? 'Cannot reach the PDF Buddy API. Is the backend running?'
        : 'The message could not be sent.',
      0,
    )
  }

  if (!response.ok) {
    if (response.status === 401) {
      window.dispatchEvent(new Event('pdfbuddy:unauthorized'))
    }
    throw await readError(response)
  }
  if (!response.body) {
    throw new ApiError('Streaming is not supported by this browser.', 0)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  const dispatch = (rawEvent: string) => {
    let eventName = 'message'
    const dataLines: string[] = []
    for (const line of rawEvent.split('\n')) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trimStart())
      }
    }
    if (dataLines.length === 0) return
    const rawData = dataLines.join('\n')

    try {
      if (eventName === 'sources') {
        const payload = JSON.parse(rawData) as { sources?: Citation[] }
        handlers.onSources?.(payload.sources ?? [])
      } else if (eventName === 'delta') {
        const payload = JSON.parse(rawData) as { text?: string }
        if (payload.text) handlers.onDelta?.(payload.text)
      } else if (eventName === 'done') {
        handlers.onDone?.(
          JSON.parse(rawData) as { message: ChatMessage; title: string },
        )
      } else if (eventName === 'error') {
        handlers.onError?.(
          JSON.parse(rawData) as { message: string; detail?: string },
        )
      }
    } catch {
      // Ignore malformed SSE frames and keep reading.
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
      const frames = buffer.split('\n\n')
      buffer = frames.pop() ?? ''
      for (const frame of frames) dispatch(frame)
    }
    buffer += decoder.decode()
    if (buffer.trim()) dispatch(buffer.replace(/\r\n/g, '\n'))
  } catch (error) {
    if (signal.aborted) return
    throw error
  } finally {
    reader.releaseLock()
  }
}

export const api = {
  health: () => request<Health>('/health'),
  stats: () => request<Stats>('/stats'),

  auth: {
    session: () => request<AuthSession>('/auth/session'),
    login: (password: string) =>
      request<AuthSession>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ password }),
      }),
    logout: () => request<void>('/auth/logout', { method: 'POST' }),
  },

  settings: {
    get: () => request<AppSettings>('/settings'),
    update: (payload: SettingsUpdate) =>
      request<AppSettings>('/settings', { method: 'PUT', body: JSON.stringify(payload) }),
  },

  collections: {
    list: () => request<Collection[]>('/collections'),
    create: (payload: { name: string; description?: string | null }) =>
      request<Collection>('/collections', { method: 'POST', body: JSON.stringify(payload) }),
    update: (id: string, payload: { name?: string; description?: string | null }) =>
      request<Collection>(`/collections/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    remove: (id: string) => request<void>(`/collections/${id}`, { method: 'DELETE' }),
  },

  documents: {
    list: () => request<DocumentItem[]>('/documents'),
    upload: (file: File, collectionId?: string) => {
      const form = new FormData()
      form.append('file', file)
      if (collectionId) form.append('collection_id', collectionId)
      return request<DocumentItem>('/documents', { method: 'POST', body: form })
    },
    remove: (id: string) => request<void>(`/documents/${id}`, { method: 'DELETE' }),
    reprocess: (id: string) =>
      request<DocumentItem>(`/documents/${id}/reprocess`, { method: 'POST' }),
  },

  conversations: {
    list: () => request<Conversation[]>('/conversations'),
    get: (id: string) => request<Conversation>(`/conversations/${id}`),
    create: (payload: { title?: string; collection_id?: string | null; document_ids?: string[] }) =>
      request<Conversation>('/conversations', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    update: (
      id: string,
      payload: { title?: string; collection_id?: string | null; document_ids?: string[] },
    ) =>
      request<Conversation>(`/conversations/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
    remove: (id: string) => request<void>(`/conversations/${id}`, { method: 'DELETE' }),
  },
}
