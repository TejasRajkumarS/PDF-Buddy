import {
  AlertCircle,
  ArrowUp,
  ArrowUpRight,
  Check,
  ChevronDown,
  Copy,
  FilePlus2,
  FileText,
  FolderOpen,
  KeyRound,
  Library,
  Loader2,
  Square,
  Upload,
  X,
} from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import Markdown, { defaultUrlTransform, type Components } from 'react-markdown'
import { Link, useNavigate, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { PdfViewer } from '@/components/PdfViewer'
import { api, streamChatMessage } from '@/lib/api'
import {
  queryKeys,
  useCollections,
  useConversation,
  useDocuments,
  useSettings,
} from '@/lib/queries'
import type { ChatMessage, Citation, Collection, Conversation, DocumentItem } from '@/lib/types'
import { cn } from '@/lib/utils'
import { useQueryClient } from '@tanstack/react-query'

const suggestions = [
  {
    title: 'Find a detail',
    prompt: 'What do my documents say about renewal?',
  },
  {
    title: 'Summarize',
    prompt: 'Summarize the main points in five bullets.',
  },
  {
    title: 'Cross-check',
    prompt: 'Do these documents agree on pricing?',
  },
]

function newMessage(role: ChatMessage['role'], content: string): ChatMessage {
  return {
    id: `pending-${crypto.randomUUID()}`,
    role,
    content,
    sources: [],
    model: null,
    prompt_tokens: 0,
    completion_tokens: 0,
    created_at: new Date().toISOString(),
  }
}

function preprocessCitations(content: string): string {
  return content
    .split(/(```[\s\S]*?```|`[^`\n]*`)/g)
    .map((part, index) =>
      index % 2 === 1 ? part : part.replace(/\[(\d+)\](?!\()/g, '[[$1]](cite:$1)'),
    )
    .join('')
}

function urlTransform(url: string): string {
  return url.startsWith('cite:') ? url : defaultUrlTransform(url)
}

function SearchingIndicator() {
  return (
    <span className="inline-flex items-center gap-2 py-1 text-sm text-muted" role="status">
      <span aria-hidden="true" className="h-2 w-2 bg-primary motion-safe:animate-pulse" />
      Searching your library
    </span>
  )
}

interface AssistantMessageProps {
  message: ChatMessage
  streaming: boolean
  onCite: (index: number) => void
  onOpenSource: (source: Citation) => void
}

function AssistantMessage({
  message,
  streaming,
  onCite,
  onOpenSource,
}: AssistantMessageProps) {
  const [copied, setCopied] = useState(false)

  const components: Components = {
    a({ href, children }) {
      if (href?.startsWith('cite:')) {
        const index = Number(href.slice(5))
        if (Number.isInteger(index) && index > 0) {
          return (
            <button
              type="button"
              onClick={() => onCite(index)}
              title={`Jump to source ${index}`}
              className="cite-marker"
            >
              [{index}]
            </button>
          )
        }
      }
      return (
        <a
          href={href}
          target="_blank"
          rel="noreferrer"
          className="text-primary underline decoration-primary/40 underline-offset-4 transition-colors hover:decoration-primary"
        >
          {children}
        </a>
      )
    },
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      toast.error('Could not copy the answer')
    }
  }

  return (
    <div className="group py-5">
      <div className="flex items-center gap-2">
        <span className="text-[13px] font-medium text-foreground">PDF Buddy</span>
        {streaming ? (
          <span className="text-[11px] text-muted/70">writing answer…</span>
        ) : null}
        {message.content ? (
          <button
            type="button"
            onClick={copy}
            aria-label="Copy answer"
            className="ml-auto rounded-md p-1.5 text-muted/70 opacity-60 transition-all hover:bg-white/[0.05] hover:text-foreground focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 sm:opacity-0 sm:group-hover:opacity-100"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
          </button>
        ) : null}
      </div>

      <div className="chat-markdown mt-2">
        {message.content ? (
          <>
            <Markdown
              remarkPlugins={[remarkGfm]}
              components={components}
              urlTransform={urlTransform}
            >
              {preprocessCitations(message.content)}
            </Markdown>
            {streaming ? (
              <span className="ml-0.5 inline-block h-[1.05em] w-[2px] translate-y-[2px] bg-primary/80" />
            ) : null}
          </>
        ) : streaming ? (
          <SearchingIndicator />
        ) : (
          <p className="text-sm text-muted/70">No answer was produced.</p>
        )}
      </div>

      {message.sources.length > 0 ? (
        <div className="mt-4">
          <div className="mb-2 text-[12px] font-medium text-muted">Sources</div>
          <div className="flex flex-wrap gap-2">
            {message.sources.map((source, index) => (
              <SourceChip
                key={`${source.chunk_id ?? source.document_id}-${index}`}
                source={source}
                messageId={message.id}
                onOpen={onOpenSource}
              />
            ))}
          </div>
        </div>
      ) : null}
    </div>
  )
}

function SourceChip({
  source,
  messageId,
  onOpen,
}: {
  source: Citation
  messageId: string
  onOpen: (source: Citation) => void
}) {
  const index = source.index ?? 1
  const page = source.page && source.page > 0 ? ` · p. ${source.page}` : ''
  const url = source.document_id
    ? `/api/documents/${source.document_id}/file${page ? `#page=${source.page}` : ''}`
    : undefined

  return (
    <a
      id={`source-${messageId}-${index}`}
      href={url}
      target="_blank"
      rel="noreferrer"
      title={source.snippet}
      onClick={(event) => {
        if (!source.document_id) return
        event.preventDefault()
        onOpen(source)
      }}
      className="flex max-w-full scroll-m-24 items-center gap-1.5 rounded-md border border-border bg-surface-2 px-2.5 py-1.5 text-[11px] text-muted transition-colors hover:border-primary/30 hover:bg-surface-3 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
    >
      <FileText className="h-3 w-3 shrink-0 text-primary" />
      <span className="max-w-[200px] truncate font-medium text-foreground/85">
        {source.document_name ?? 'Document'}
      </span>
      {source.page ? <span className="shrink-0 text-muted/80">p. {source.page}</span> : null}
      <span className="shrink-0 font-mono text-[10px] text-primary/80">[{index}]</span>
    </a>
  )
}

type ChatScope =
  | { kind: 'all' }
  | { kind: 'collection'; id: string }
  | { kind: 'documents'; ids: string[] }

function scopeFromConversation(conversation: Conversation | undefined): ChatScope {
  if (conversation?.collection_id) {
    return { kind: 'collection', id: conversation.collection_id }
  }
  if (conversation?.document_ids?.length) {
    return { kind: 'documents', ids: conversation.document_ids }
  }
  return { kind: 'all' }
}

function scopePayload(scope: ChatScope) {
  return {
    collection_id: scope.kind === 'collection' ? scope.id : null,
    document_ids: scope.kind === 'documents' ? scope.ids : [],
  }
}

interface ScopeOptionProps {
  selected: boolean
  icon: typeof FileText
  title: string
  meta?: string
  onClick: () => void
}

function ScopeOption({ selected, icon: Icon, title, meta, onClick }: ScopeOptionProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-[12px] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60',
        selected
          ? 'bg-primary/10 text-foreground'
          : 'text-muted hover:bg-white/[0.04] hover:text-foreground',
      )}
    >
      <Icon className={cn('h-3.5 w-3.5 shrink-0', selected ? 'text-primary' : 'text-muted/70')} />
      <span className="min-w-0 flex-1 truncate">{title}</span>
      {meta ? <span className="shrink-0 text-[10px] text-muted/70">{meta}</span> : null}
      {selected ? <Check className="h-3.5 w-3.5 shrink-0 text-primary" /> : null}
    </button>
  )
}

interface ScopePickerProps {
  scope: ChatScope
  label: string
  collections: Collection[]
  documents: DocumentItem[]
  saving: boolean
  onSelect: (scope: ChatScope) => void
}

function ScopePicker({
  scope,
  label,
  collections,
  documents,
  saving,
  onSelect,
}: ScopePickerProps) {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (!open) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open])

  const choose = (next: ChatScope) => {
    onSelect(next)
    setOpen(false)
  }

  return (
    <div className="relative min-w-0">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={`Search scope: ${label}`}
        className="flex h-8 max-w-[220px] items-center gap-1.5 rounded-md border border-border bg-surface-2 px-2.5 py-1 text-[11px] text-muted transition-colors hover:border-primary/25 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
      >
        <span className="truncate">{label}</span>
        {saving ? (
          <Loader2 className="h-3 w-3 shrink-0 animate-spin text-primary" />
        ) : (
          <ChevronDown
            className={cn('h-3 w-3 shrink-0 transition-transform', open && 'rotate-180')}
          />
        )}
      </button>

      {open ? (
        <>
          <button
            type="button"
            aria-label="Close search scope"
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-30 cursor-default"
          />
          <div
            role="dialog"
            aria-label="Search scope"
            className="panel-popover absolute bottom-full left-0 z-40 mb-2 w-80 max-w-[calc(100vw-2.5rem)] overflow-hidden rounded-lg"
          >
            <div className="max-h-[min(24rem,60vh)] overflow-y-auto p-1.5">
              <ScopeOption
                selected={scope.kind === 'all'}
                icon={Library}
                title="All documents"
                meta={`${documents.length}`}
                onClick={() => choose({ kind: 'all' })}
              />

              {collections.length > 0 ? (
                <>
                  <div className="px-2.5 pb-1 pt-3 text-[11px] font-medium text-muted/70">
                    Collections
                  </div>
                  {collections.map((collection) => (
                    <ScopeOption
                      key={collection.id}
                      selected={scope.kind === 'collection' && scope.id === collection.id}
                      icon={FolderOpen}
                      title={collection.name}
                      meta={`${collection.document_count}`}
                      onClick={() => choose({ kind: 'collection', id: collection.id })}
                    />
                  ))}
                </>
              ) : null}

              {documents.length > 0 ? (
                <>
                  <div className="px-2.5 pb-1 pt-3 text-[11px] font-medium text-muted/70">
                    One document
                  </div>
                  {documents.map((document) => (
                    <ScopeOption
                      key={document.id}
                      selected={
                        scope.kind === 'documents' &&
                        scope.ids.length === 1 &&
                        scope.ids[0] === document.id
                      }
                      icon={FileText}
                      title={document.filename}
                      meta={
                        document.page_count
                          ? `${document.page_count} ${document.page_count === 1 ? 'page' : 'pages'}`
                          : undefined
                      }
                      onClick={() => choose({ kind: 'documents', ids: [document.id] })}
                    />
                  ))}
                </>
              ) : null}

              {collections.length === 0 && documents.length === 0 ? (
                <p className="px-2.5 py-4 text-[12px] leading-relaxed text-muted">
                  No ready documents yet. Upload a file in the library to choose a scope.
                </p>
              ) : null}
            </div>
            <div className="border-t border-border/60 px-3 py-2 text-[11px] text-muted/70">
              New questions search only this scope.
            </div>
          </div>
        </>
      ) : null}
    </div>
  )
}

export function ChatPage() {
  const { conversationId } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const conversation = useConversation(conversationId)
  const settings = useSettings()
  const collections = useCollections()
  const documents = useDocuments()

  const [draft, setDraft] = useState('')
  const [localMessages, setLocalMessages] = useState<ChatMessage[] | null>(null)
  const [localTitle, setLocalTitle] = useState<string | null>(null)
  const [localScope, setLocalScope] = useState<ChatScope | null>(null)
  const [scopeSaving, setScopeSaving] = useState(false)
  const [streaming, setStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [viewerSource, setViewerSource] = useState<Citation | null>(null)

  const abortRef = useRef<AbortController | null>(null)
  const activeIdRef = useRef<string | null>(conversationId ?? null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  const messages = localMessages ?? conversation.data?.messages ?? []
  const title = localTitle ?? conversation.data?.title ?? 'New chat'
  const keyReady = settings.data?.api_key_set === true
  const readyDocuments = (documents.data ?? []).filter(
    (document) => document.status === 'ready',
  )
  const hasDocuments = readyDocuments.length > 0
  const scope = localScope ?? scopeFromConversation(conversation.data)
  const scopeLabel =
    scope.kind === 'all'
      ? 'All documents'
      : scope.kind === 'collection'
        ? (collections.data?.find((collection) => collection.id === scope.id)?.name ??
          'Collection')
        : scope.ids.length === 1
          ? (readyDocuments.find((document) => document.id === scope.ids[0])?.filename ??
            '1 document')
          : `${scope.ids.length} documents`

  useEffect(() => {
    if (conversationId === activeIdRef.current) return
    abortRef.current?.abort()
    abortRef.current = null
    activeIdRef.current = conversationId ?? null
    setLocalMessages(null)
    setLocalTitle(null)
    setLocalScope(null)
    setScopeSaving(false)
    setStreaming(false)
    setError(null)
  }, [conversationId])

  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea) return
    textarea.style.height = '0px'
    textarea.style.height = `${Math.min(textarea.scrollHeight, 168)}px`
  }, [draft])

  const lastMessageContent = messages.at(-1)?.content

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: 'end' })
  }, [messages.length, lastMessageContent, streaming])

  useEffect(() => {
    return () => abortRef.current?.abort()
  }, [])

  const scrollToSource = (messageId: string, index: number) => {
    const element = document.getElementById(`source-${messageId}-${index}`)
    if (!element) return
    element.scrollIntoView({ behavior: 'smooth', block: 'center' })
    element.classList.add('ring-2', 'ring-primary/70')
    window.setTimeout(() => {
      element.classList.remove('ring-2', 'ring-primary/70')
    }, 1600)
  }

  const openCitation = (message: ChatMessage, index: number) => {
    const source =
      message.sources.find((item) => item.index === index) ?? message.sources[index - 1]
    if (source?.document_id) {
      setViewerSource(source)
      return
    }
    scrollToSource(message.id, index)
  }

  const viewerPageCount = documents.data?.find(
    (document) => document.id === viewerSource?.document_id,
  )?.page_count

  const updateAssistant = (id: string, patch: (message: ChatMessage) => ChatMessage) => {
    setLocalMessages((current) =>
      current ? current.map((message) => (message.id === id ? patch(message) : message)) : current,
    )
  }

  const chooseScope = async (next: ChatScope) => {
    setLocalScope(next)
    const id = activeIdRef.current
    if (!id) return

    setScopeSaving(true)
    try {
      await api.conversations.update(id, scopePayload(next))
    } catch (scopeError) {
      if (activeIdRef.current === id) {
        setLocalScope(null)
        toast.error(
          scopeError instanceof Error ? scopeError.message : 'Could not change the search scope',
        )
      }
    } finally {
      if (activeIdRef.current === id) setScopeSaving(false)
    }
  }

  const send = async (override?: string) => {
    const text = (override ?? draft).trim()
    if (!text || streaming || !keyReady || scopeSaving) return

    setDraft('')
    setError(null)

    let id = activeIdRef.current
    if (!id) {
      try {
        const created = await api.conversations.create(scopePayload(scope))
        id = created.id
        activeIdRef.current = id
        queryClient.setQueryData(queryKeys.conversation(id), {
          ...created,
          messages: [],
        })
        navigate(`/chat/${id}`, { replace: true })
      } catch (createError) {
        setError(
          createError instanceof Error
            ? createError.message
            : 'Could not start a conversation',
        )
        return
      }
    }

    const base = localMessages ?? conversation.data?.messages ?? []
    const userMessage = newMessage('user', text)
    const assistantMessage = newMessage('assistant', '')
    setLocalMessages([...base, userMessage, assistantMessage])

    const controller = new AbortController()
    abortRef.current = controller
    setStreaming(true)

    let accumulated = ''

    const assistantId = assistantMessage.id

    try {
      await streamChatMessage(
        id,
        text,
        {
          onSources: (next) => {
            updateAssistant(assistantId, (message) => ({ ...message, sources: next }))
          },
          onDelta: (chunk) => {
            accumulated += chunk
            updateAssistant(assistantId, (message) => ({
              ...message,
              content: accumulated,
            }))
          },
          onDone: ({ message, title: nextTitle }) => {
            setLocalMessages((current) =>
              current
                ? current.map((item) => (item.id === assistantId ? message : item))
                : [message],
            )
            if (nextTitle) setLocalTitle(nextTitle)
            queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
            if (id) {
              queryClient.invalidateQueries({ queryKey: queryKeys.conversation(id) })
            }
          },
          onError: ({ message }) => {
            setError(message)
            updateAssistant(assistantId, (item) =>
              item.content.trim()
                ? item
                : {
                    ...item,
                    content:
                      "I couldn't complete that answer. Check the error above and try again.",
                  },
            )
          },
        },
        controller.signal,
      )
    } catch (streamError) {
      if (!controller.signal.aborted) {
        const message =
          streamError instanceof Error ? streamError.message : 'The message could not be sent'
        setError(message)
        updateAssistant(assistantId, (item) =>
          item.content.trim()
            ? item
            : {
                ...item,
                content: "I couldn't complete that answer. Check the error above and try again.",
              },
        )
      }
    } finally {
      if (abortRef.current === controller) abortRef.current = null
      setStreaming(false)
    }
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    void send()
  }

  const stop = () => {
    abortRef.current?.abort()
    setStreaming(false)
  }

  const showEmptyState = messages.length === 0

  return (
    <div className="flex min-h-[calc(100dvh-3.5rem)] flex-col lg:h-dvh">
      <header className="flex h-16 shrink-0 items-center gap-4 border-b border-border/60 px-5 sm:px-8">
        <div className="min-w-0 truncate text-sm font-medium text-foreground">{title}</div>
      </header>

      <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col px-4 sm:px-6">
        <div className="min-h-0 flex-1 overflow-y-auto">
          {conversation.isLoading && conversationId && !localMessages ? (
            <div className="flex h-full items-center justify-center gap-2 text-muted">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span className="text-sm">Loading conversation</span>
            </div>
          ) : conversation.isError && !localMessages ? (
            <div className="flex h-full flex-col items-start justify-center gap-3">
              <AlertCircle className="h-5 w-5 text-danger" />
              <p className="text-sm text-muted">This conversation could not be loaded.</p>
              <Link to="/chat" className="text-sm font-medium text-primary hover:underline">
                Start a new chat
              </Link>
            </div>
          ) : showEmptyState ? (
            <div className="flex min-h-full flex-col justify-center py-10">
              <span
                aria-hidden="true"
                className="relative mb-5 grid h-11 w-11 place-items-center overflow-hidden self-start rounded-lg border border-border bg-surface-2 text-primary"
              >
                <FileText className="h-5 w-5" />
                <img
                  src="/logo.png"
                  alt=""
                  draggable={false}
                  onError={(event) => event.currentTarget.remove()}
                  className="absolute inset-0 h-full w-full object-cover"
                />
              </span>
              <h1 className="text-balance text-2xl font-semibold tracking-tight text-foreground">
                {hasDocuments ? 'Ask a question' : 'Nothing to search yet'}
              </h1>
              <p className="mt-2 max-w-md text-sm leading-relaxed text-muted">
                {hasDocuments
                  ? 'Answers come from your documents and cite the page they came from.'
                  : 'Add a PDF, Word file, spreadsheet, text or Markdown file, then ask a question. Answers cite the page they came from.'}
              </p>

              {hasDocuments ? (
                <div className="mt-8 w-full max-w-xl border-t border-border">
                  {suggestions.map(({ title: suggestionTitle, prompt }, index) => (
                    <button
                      key={suggestionTitle}
                      type="button"
                      onClick={() => {
                        setDraft(prompt)
                        textareaRef.current?.focus()
                      }}
                      className="group flex w-full items-baseline gap-4 border-b border-border px-2 py-3 text-left transition-colors hover:bg-surface/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                    >
                      <span className="font-mono text-[11px] text-muted/70">
                        {String(index + 1).padStart(2, '0')}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-medium text-foreground">
                          {suggestionTitle}
                        </span>
                        <span className="mt-0.5 block truncate text-[13px] text-muted">
                          {prompt}
                        </span>
                      </span>
                      <ArrowUpRight className="h-4 w-4 shrink-0 self-center text-muted/50 transition-colors group-hover:text-primary" />
                    </button>
                  ))}
                </div>
              ) : (
                <div className="mt-6 flex flex-wrap items-center gap-3">
                  <Link
                    to="/library"
                    className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-background transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background"
                  >
                    <Upload className="h-4 w-4" />
                    Add a document
                  </Link>
                  <span className="font-mono text-[11px] text-muted/80">
                    PDF · DOCX · XLSX · TXT · MD
                  </span>
                </div>
              )}
            </div>
          ) : (
            <div className="pb-4 pt-2">
              {messages.map((message) =>
                message.role === 'user' ? (
                  <div key={message.id} className="flex justify-end py-3.5 pl-10">
                    <div className="max-w-[85%] rounded-md border border-border bg-surface-2 px-4 py-3 text-[14px] leading-relaxed text-foreground">
                      {message.content}
                    </div>
                  </div>
                ) : (
                  <AssistantMessage
                    key={message.id}
                    message={message}
                    streaming={
                      streaming && message.id === messages.at(-1)?.id
                    }
                    onCite={(index) => openCitation(message, index)}
                    onOpenSource={setViewerSource}
                  />
                ),
              )}
              <div ref={bottomRef} className="h-1" />
            </div>
          )}
        </div>

        <div className="sticky bottom-0 shrink-0 border-t border-border/60 bg-background pb-5 pt-4">
          {error ? (
            <div
              role="alert"
              className="mb-2.5 flex items-start gap-2.5 rounded-md border border-danger/20 bg-danger/[0.07] px-3.5 py-2.5 text-[12px] leading-relaxed text-danger"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div className="flex-1">{error}</div>
              <button
                type="button"
                onClick={() => setError(null)}
                className="rounded p-0.5 text-danger/60 transition-colors hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-danger/60"
                aria-label="Dismiss error"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : null}

          <form onSubmit={handleSubmit}>
            <div
              className={cn(
                'panel-flat rounded-lg p-2.5 pl-3.5 transition-colors focus-within:border-primary/40',
                !keyReady && 'opacity-80',
              )}
            >
              <textarea
                ref={textareaRef}
                rows={1}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault()
                    void send()
                  }
                }}
                placeholder={
                  keyReady
                    ? 'Ask a question about your documents…'
                    : 'Add your API key in Settings to start chatting'
                }
                aria-label="Message"
                disabled={!keyReady}
                className="max-h-42 min-h-11 w-full resize-none bg-transparent py-2.5 text-sm leading-relaxed text-foreground placeholder:text-muted/55 focus:outline-none disabled:cursor-not-allowed"
              />
              <div className="flex items-center justify-between gap-3 px-0.5 pb-1 pt-1.5">
                <div className="flex min-w-0 items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => navigate('/library')}
                    aria-label="Add documents"
                    title="Add documents"
                    className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-muted/60 transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                  >
                    <FilePlus2 className="h-4 w-4" />
                  </button>
                  <ScopePicker
                    scope={scope}
                    label={scopeLabel}
                    collections={collections.data ?? []}
                    documents={readyDocuments}
                    saving={scopeSaving}
                    onSelect={(next) => {
                      void chooseScope(next)
                    }}
                  />
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {streaming ? (
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={stop}
                      aria-label="Stop generating"
                      className="text-primary"
                    >
                      <Square className="h-3.5 w-3.5 fill-current" />
                    </Button>
                  ) : (
                    <Button
                      type="submit"
                      variant="primary"
                      size="icon"
                      aria-label="Send message"
                      disabled={!keyReady || draft.trim().length === 0 || scopeSaving}
                    >
                      <ArrowUp className="h-4 w-4" />
                    </Button>
                  )}
                </div>
              </div>
            </div>
          </form>

          {settings.data && !settings.data.api_key_set ? (
            <p className="mt-2.5 flex items-center gap-1.5 text-[11px] text-warning">
              <KeyRound className="h-3 w-3" />
              <Link to="/settings" className="font-medium underline-offset-4 hover:underline">
                Add your API key
              </Link>{' '}
              to get answers from your files.
            </p>
          ) : null}
        </div>
      </div>

      <PdfViewer
        key={viewerSource ? `${viewerSource.document_id}:${viewerSource.page}` : 'closed'}
        source={viewerSource}
        pageCount={viewerPageCount}
        onClose={() => setViewerSource(null)}
      />
    </div>
  )
}
