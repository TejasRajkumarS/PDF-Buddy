export interface Health {
  status: string
  version: string
  database: string
}

export interface AuthSession {
  auth_mode: string
  authenticated: boolean
}

export interface Stats {
  documents: number
  conversations: number
  pages: number
  chunks: number
  storage_bytes: number
}

export interface AppSettings {
  provider: string
  chat_model: string
  embedding_model: string
  embedding_dim: number
  chunk_tokens: number
  chunk_overlap: number
  retrieval_top_k: number
  rerank_enabled: boolean
  api_key_set: boolean
  auth_mode: string
  max_upload_mb: number
}

export interface SettingsUpdate {
  provider?: string
  chat_model?: string
  embedding_model?: string
  embedding_dim?: number
  chunk_tokens?: number
  chunk_overlap?: number
  retrieval_top_k?: number
  rerank_enabled?: boolean
  // Send a key to save your own, or an empty string to remove the saved key.
  api_key?: string
}

export interface Collection {
  id: string
  name: string
  description: string | null
  document_count: number
  created_at: string
  updated_at: string
}

export interface DocumentItem {
  id: string
  filename: string
  collection_id: string | null
  mime_type: string
  size_bytes: number
  page_count: number
  pages_processed: number
  chunk_count: number
  status: string
  error: string | null
  progress: number
  created_at: string
  updated_at: string
}

export interface Citation {
  index?: number
  document_id?: string
  document_name?: string
  page?: number | null
  chunk_id?: string
  snippet?: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | string
  content: string
  sources: Citation[]
  model: string | null
  prompt_tokens: number
  completion_tokens: number
  created_at: string
}

export interface Conversation {
  id: string
  title: string
  collection_id: string | null
  document_ids: string[]
  created_at: string
  updated_at: string
  messages?: ChatMessage[]
}
