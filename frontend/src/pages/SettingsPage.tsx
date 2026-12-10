import { CheckCircle2, ExternalLink, Eye, EyeOff, KeyRound, Loader2, Trash2 } from 'lucide-react'
import { useRef, useState, type FormEvent } from 'react'
import { toast } from 'sonner'

import { PageHeader } from '@/components/PageBits'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Toggle } from '@/components/ui/toggle'
import { useSettings, useUpdateSettings } from '@/lib/queries'
import { cn } from '@/lib/utils'

interface FormState {
  provider: string
  chat_model: string
  embedding_model: string
  embedding_dim: number
  chunk_tokens: number
  chunk_overlap: number
  retrieval_top_k: number
  rerank_enabled: boolean
}

interface ProviderPreset {
  id: string
  label: string
  chatModel: string
  embeddingModel: string
  embeddingDim: number
  chatSuggestions: string[]
  embeddingSuggestions: string[]
  keyUrl: string
  keyLinkLabel: string
  keyPlaceholder: string
}

const PROVIDER_PRESETS: ProviderPreset[] = [
  {
    id: 'gemini',
    label: 'Gemini',
    chatModel: 'gemini/gemini-3.5-flash-lite',
    embeddingModel: 'gemini/gemini-embedding-001',
    embeddingDim: 1536,
    chatSuggestions: [
      'gemini/gemini-3.5-flash-lite',
      'gemini/gemini-3.5-flash',
      'gemini/gemini-flash-latest',
    ],
    embeddingSuggestions: ['gemini/gemini-embedding-001'],
    keyUrl: 'https://aistudio.google.com/apikey',
    keyLinkLabel: 'Get a key from Google AI Studio',
    keyPlaceholder: 'Paste your Gemini API key',
  },
  {
    id: 'openai',
    label: 'OpenAI',
    chatModel: 'openai/gpt-4o-mini',
    embeddingModel: 'openai/text-embedding-3-small',
    embeddingDim: 1536,
    chatSuggestions: ['openai/gpt-4o-mini', 'openai/gpt-4o', 'openai/gpt-4.1-mini'],
    embeddingSuggestions: ['openai/text-embedding-3-small', 'openai/text-embedding-3-large'],
    keyUrl: 'https://platform.openai.com/api-keys',
    keyLinkLabel: 'Get a key from OpenAI',
    keyPlaceholder: 'Paste your OpenAI API key',
  },
  {
    id: 'openrouter',
    label: 'OpenRouter',
    chatModel: 'openrouter/openai/gpt-4o-mini',
    embeddingModel: 'openrouter/openai/text-embedding-3-small',
    embeddingDim: 1536,
    chatSuggestions: [
      'openrouter/openai/gpt-4o-mini',
      'openrouter/google/gemini-2.0-flash-001',
      'openrouter/meta-llama/llama-3.3-70b-instruct',
    ],
    embeddingSuggestions: ['openrouter/openai/text-embedding-3-small'],
    keyUrl: 'https://openrouter.ai/settings/keys',
    keyLinkLabel: 'Get a key from OpenRouter',
    keyPlaceholder: 'Paste your OpenRouter API key',
  },
  {
    id: 'nvidia',
    label: 'NVIDIA',
    chatModel: 'nvidia_nim/meta/llama-3.1-8b-instruct',
    embeddingModel: 'nvidia_nim/snowflake/arctic-embed-l',
    embeddingDim: 1024,
    chatSuggestions: [
      'nvidia_nim/meta/llama-3.1-8b-instruct',
      'nvidia_nim/meta/llama-3.3-70b-instruct',
      'nvidia_nim/qwen/qwen2.5-72b-instruct',
    ],
    embeddingSuggestions: ['nvidia_nim/snowflake/arctic-embed-l'],
    keyUrl: 'https://build.nvidia.com/',
    keyLinkLabel: 'Get a key from NVIDIA',
    keyPlaceholder: 'Paste your NVIDIA API key',
  },
]

interface RangeFieldProps {
  label: string
  description: string
  value: number
  min: number
  max: number
  step: number
  suffix?: string
  onChange: (value: number) => void
}

function RangeField({
  label,
  description,
  value,
  min,
  max,
  step,
  suffix,
  onChange,
}: RangeFieldProps) {
  return (
    <div>
      <div className="flex items-center justify-between gap-4">
        <label className="text-sm font-medium text-foreground">{label}</label>
        <span className="font-mono text-[12px] tabular-nums text-foreground">
          {value}
          {suffix ?? ''}
        </span>
      </div>
      <p className="mt-0.5 text-[12px] leading-relaxed text-muted">{description}</p>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        className="mt-3 h-1.5 w-full cursor-pointer appearance-none rounded-[2px] bg-surface-3 accent-primary"
        aria-label={label}
      />
    </div>
  )
}

export function SettingsPage() {
  const settings = useSettings()
  const updateSettings = useUpdateSettings()
  const [draft, setDraft] = useState<FormState | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [showApiKey, setShowApiKey] = useState(false)
  const [apiKeyError, setApiKeyError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const formErrorRef = useRef<HTMLDivElement>(null)

  const savedForm: FormState | null = settings.data
    ? {
        provider: settings.data.provider,
        chat_model: settings.data.chat_model,
        embedding_model: settings.data.embedding_model,
        embedding_dim: settings.data.embedding_dim,
        chunk_tokens: settings.data.chunk_tokens,
        chunk_overlap: settings.data.chunk_overlap,
        retrieval_top_k: settings.data.retrieval_top_k,
        rerank_enabled: settings.data.rerank_enabled,
      }
    : null
  const form = draft ?? savedForm
  const setForm = (next: FormState) => {
    setDraft(next)
    setFormError(null)
  }
  const clearFieldError = (key: string) =>
    setFieldErrors((previous) => {
      if (!previous[key]) return previous
      const next = { ...previous }
      delete next[key]
      return next
    })
  const focusFormError = () =>
    requestAnimationFrame(() => formErrorRef.current?.focus())

  const activePreset =
    PROVIDER_PRESETS.find((preset) => preset.id === form?.provider) ??
    PROVIDER_PRESETS.find((preset) => form?.chat_model.startsWith(`${preset.id}/`)) ??
    PROVIDER_PRESETS[0]

  const applyPreset = (preset: ProviderPreset) => {
    if (!form) return
    setForm({
      ...form,
      provider: preset.id,
      chat_model: preset.chatModel,
      embedding_model: preset.embeddingModel,
      embedding_dim: preset.embeddingDim,
    })
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (!form) return
    const errors: Record<string, string> = {}
    const modelOk = (value: string) => /^\S+\/\S+$/.test(value.trim())
    if (!modelOk(form.chat_model)) {
      errors['chat-model'] =
        'Use the provider/model form, for example openai/gpt-4o-mini.'
    }
    if (!modelOk(form.embedding_model)) {
      errors['embedding-model'] =
        'Use the provider/model form, for example openai/text-embedding-3-small.'
    }
    if (
      !Number.isInteger(form.embedding_dim) ||
      form.embedding_dim < 64 ||
      form.embedding_dim > 4096
    ) {
      errors['embedding-dim'] = 'Use a dimension from 64 to 4096.'
    }
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors)
      setFormError('Check the highlighted fields and try again.')
      focusFormError()
      return
    }
    setFieldErrors({})
    updateSettings.mutate(form, {
      onSuccess: () => {
        setFormError(null)
        toast.success('Settings saved')
      },
      onError: (error) => {
        setFormError(error instanceof Error ? error.message : 'Could not save settings')
        focusFormError()
      },
    })
  }

  const saveApiKey = () => {
    const trimmed = apiKey.trim()
    if (!trimmed) return
    if (/\s/.test(trimmed)) {
      setApiKeyError('The API key cannot contain spaces.')
      document.getElementById('api-key')?.focus()
      return
    }
    setApiKeyError(null)
    updateSettings.mutate(
      { api_key: trimmed },
      {
        onSuccess: () => {
          setApiKey('')
          setShowApiKey(false)
          setApiKeyError(null)
          toast.success('Your API key saved')
        },
        onError: (error) => {
          setApiKeyError(error instanceof Error ? error.message : 'Could not save the key')
        },
      },
    )
  }

  const removeApiKey = () => {
    updateSettings.mutate(
      { api_key: '' },
      {
        onSuccess: () => {
          setApiKey('')
          setShowApiKey(false)
          setApiKeyError(null)
          toast.success('Your API key removed')
        },
        onError: (error) => {
          setApiKeyError(error instanceof Error ? error.message : 'Could not remove the key')
        },
      },
    )
  }

  const updateChunkTokens = (tokens: number) => {
    if (!form) return
    const overlap =
      form.chunk_overlap >= tokens
        ? Math.max(0, Math.round((tokens * 0.15) / 10) * 10)
        : form.chunk_overlap
    setForm({ ...form, chunk_tokens: tokens, chunk_overlap: overlap })
  }

  return (
    <div className="mx-auto w-full max-w-4xl px-5 py-8 sm:px-8 lg:py-10">
      <PageHeader
        title="Settings"
        description="Models, retrieval, and privacy."
        actions={
          <Button
            type="submit"
            form="settings-form"
            variant="primary"
            disabled={!form || updateSettings.isPending}
          >
            {updateSettings.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : null}
            Save changes
          </Button>
        }
      />

      {!form || !settings.data ? (
        <p className="mt-8 text-sm text-muted" role="status">
          Loading settings...
        </p>
      ) : (
        <form id="settings-form" onSubmit={handleSubmit} className="mt-8 space-y-4">
          {formError ? (
            <div
              ref={formErrorRef}
              tabIndex={-1}
              role="alert"
              className="rounded-md border border-danger/25 bg-danger/[0.07] px-4 py-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-danger/50"
            >
              <p className="text-sm font-medium text-danger">{formError}</p>
              {Object.entries(fieldErrors).length > 0 ? (
                <ul className="mt-1.5 space-y-0.5 text-[13px] text-danger/90">
                  {Object.entries(fieldErrors).map(([field, message]) => (
                    <li key={field}>
                      <a
                        href={`#${field}`}
                        onClick={(event) => {
                          event.preventDefault()
                          document.getElementById(field)?.focus()
                        }}
                        className="font-medium underline underline-offset-2 hover:decoration-2"
                      >
                        {message}
                      </a>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}
          <section className="surface-card p-5 sm:p-6">
            <h2 className="text-sm font-semibold text-foreground">AI provider</h2>
            <p className="mt-1 text-[13px] leading-relaxed text-muted">
              Pick a provider, add your own API key for it, and choose chat and embedding
              models. No API key is stored in backend/.env.
            </p>

            <div
              className="mt-4 grid grid-cols-2 gap-2 lg:grid-cols-4"
              role="group"
              aria-label="AI provider"
            >
              {PROVIDER_PRESETS.map((preset) => {
                const selected = form.provider === preset.id
                return (
                  <button
                    key={preset.id}
                    type="button"
                    aria-pressed={selected}
                    onClick={() => applyPreset(preset)}
                    className={cn(
                      'rounded-md border px-3.5 py-2.5 text-left text-sm font-medium transition-colors',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60',
                      selected
                        ? 'border-primary/50 bg-surface-3 text-foreground'
                        : 'border-border bg-surface-2 text-muted hover:border-primary/25 hover:text-foreground',
                    )}
                  >
                    {preset.label}
                  </button>
                )
              })}
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-muted/80">
              A preset fills in chat and embedding models for that provider. You can edit both
              models below, then press Save changes. Your key must belong to the provider you
              pick.
            </p>

            {settings.data.api_key_set ? (
              <div className="mt-4 inline-flex items-center gap-1.5 text-[12px] font-medium text-success">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Your API key is saved and in use
              </div>
            ) : (
              <div className="mt-4 rounded-md border border-warning/20 bg-warning/[0.06] p-4">
                <div className="flex items-start gap-3">
                  <KeyRound className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
                  <div>
                    <div className="text-sm font-medium text-warning">Add your API key</div>
                    <p className="mt-1 text-[13px] leading-relaxed text-muted">
                      Paste a key from {activePreset.label} below. It is saved on this server
                      and used for chat and embeddings.
                    </p>
                  </div>
                </div>
              </div>
            )}

            <div className="mt-4">
              <label
                htmlFor="api-key"
                className="mb-1.5 block text-[13px] font-medium text-foreground"
              >
                Your {activePreset.label} API key
              </label>
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative min-w-56 flex-1">
                  <Input
                    id="api-key"
                    type={showApiKey ? 'text' : 'password'}
                    value={apiKey}
                    onChange={(event) => {
                      setApiKey(event.target.value)
                      if (apiKeyError) setApiKeyError(null)
                    }}
                    aria-invalid={apiKeyError ? true : undefined}
                    aria-describedby={apiKeyError ? 'api-key-error' : undefined}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter') {
                        event.preventDefault()
                        saveApiKey()
                      }
                    }}
                    placeholder={activePreset.keyPlaceholder}
                    autoComplete="off"
                    spellCheck={false}
                    className="pr-11 font-mono text-[13px]"
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey((shown) => !shown)}
                    aria-label={showApiKey ? 'Hide API key' : 'Show API key'}
                    className="absolute right-1.5 top-1/2 grid h-9 w-9 -translate-y-1/2 place-items-center rounded-md text-muted transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                  >
                    {showApiKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                <Button
                  type="button"
                  variant="primary"
                  onClick={saveApiKey}
                  disabled={apiKey.trim().length === 0 || updateSettings.isPending}
                >
                  {updateSettings.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <KeyRound className="h-4 w-4" />
                  )}
                  {settings.data.api_key_set ? 'Replace key' : 'Save key'}
                </Button>
                {settings.data.api_key_set ? (
                  <Button
                    type="button"
                    variant="danger"
                    onClick={removeApiKey}
                    disabled={updateSettings.isPending}
                  >
                    <Trash2 className="h-4 w-4" />
                    Remove key
                  </Button>
                ) : null}
              </div>
              {apiKeyError ? (
                <p
                  id="api-key-error"
                  role="alert"
                  className="mt-2 text-[12px] leading-relaxed text-danger"
                >
                  {apiKeyError}
                </p>
              ) : null}
              <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
                <a
                  href={activePreset.keyUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-[12px] font-medium text-primary hover:underline"
                >
                  {activePreset.keyLinkLabel}
                  <ExternalLink className="h-3 w-3" />
                </a>
                <span className="text-[11px] leading-relaxed text-muted/80">
                  Stored on this server only. The key is never sent back to the browser, and it
                  takes effect right away for new chats and document uploads.
                </span>
              </div>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label
                  htmlFor="chat-model"
                  className="mb-1.5 block text-[13px] font-medium text-foreground"
                >
                  Chat model
                </label>
                <Input
                  id="chat-model"
                  list="chat-model-options"
                  value={form.chat_model}
                  onChange={(event) => {
                    clearFieldError('chat-model')
                    setForm({ ...form, chat_model: event.target.value })
                  }}
                  aria-invalid={fieldErrors['chat-model'] ? true : undefined}
                  aria-describedby={
                    fieldErrors['chat-model'] ? 'chat-model-error' : undefined
                  }
                  spellCheck={false}
                  className="font-mono text-[13px]"
                />
                {fieldErrors['chat-model'] ? (
                  <p
                    id="chat-model-error"
                    role="alert"
                    className="mt-1.5 text-[12px] leading-relaxed text-danger"
                  >
                    {fieldErrors['chat-model']}
                  </p>
                ) : null}
                <datalist id="chat-model-options">
                  {activePreset.chatSuggestions.map((model) => (
                    <option key={model} value={model} />
                  ))}
                </datalist>
              </div>
              <div>
                <label
                  htmlFor="embedding-model"
                  className="mb-1.5 block text-[13px] font-medium text-foreground"
                >
                  Embedding model
                </label>
                <Input
                  id="embedding-model"
                  list="embedding-model-options"
                  value={form.embedding_model}
                  onChange={(event) => {
                    clearFieldError('embedding-model')
                    setForm({ ...form, embedding_model: event.target.value })
                  }}
                  aria-invalid={fieldErrors['embedding-model'] ? true : undefined}
                  aria-describedby={
                    fieldErrors['embedding-model'] ? 'embedding-model-error' : undefined
                  }
                  spellCheck={false}
                  className="font-mono text-[13px]"
                />
                {fieldErrors['embedding-model'] ? (
                  <p
                    id="embedding-model-error"
                    role="alert"
                    className="mt-1.5 text-[12px] leading-relaxed text-danger"
                  >
                    {fieldErrors['embedding-model']}
                  </p>
                ) : null}
                <datalist id="embedding-model-options">
                  {activePreset.embeddingSuggestions.map((model) => (
                    <option key={model} value={model} />
                  ))}
                </datalist>
              </div>
              <div>
                <label
                  htmlFor="embedding-dim"
                  className="mb-1.5 block text-[13px] font-medium text-foreground"
                >
                  Embedding dimension
                </label>
                <Input
                  id="embedding-dim"
                  type="number"
                  min={64}
                  max={4096}
                  step={64}
                  value={form.embedding_dim}
                  onChange={(event) => {
                    clearFieldError('embedding-dim')
                    setForm({ ...form, embedding_dim: Number(event.target.value) })
                  }}
                  aria-invalid={fieldErrors['embedding-dim'] ? true : undefined}
                  aria-describedby={
                    fieldErrors['embedding-dim'] ? 'embedding-dim-error' : undefined
                  }
                  spellCheck={false}
                  className="font-mono text-[13px]"
                />
                {fieldErrors['embedding-dim'] ? (
                  <p
                    id="embedding-dim-error"
                    role="alert"
                    className="mt-1.5 text-[12px] leading-relaxed text-danger"
                  >
                    {fieldErrors['embedding-dim']}
                  </p>
                ) : null}
              </div>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-muted/70">
              Changing the embedding model or dimension requires a full re-index. Reprocess
              your documents from the Library after changing them.
            </p>
          </section>

          <section className="surface-card p-5 sm:p-6">
            <h2 className="text-sm font-semibold text-foreground">Retrieval</h2>
            <p className="mt-1 text-[13px] leading-relaxed text-muted">
              Chunking applies to new uploads. Source count applies to every answer.
            </p>

            <div className="mt-6 grid gap-7 sm:grid-cols-2">
              <RangeField
                label="Chunk size"
                description="Tokens per chunk. Larger chunks keep more context; smaller ones retrieve more precisely."
                value={form.chunk_tokens}
                min={200}
                max={2000}
                step={50}
                suffix=" tokens"
                onChange={updateChunkTokens}
              />
              <RangeField
                label="Chunk overlap"
                description="Tokens shared between chunks so ideas across a boundary are not lost."
                value={form.chunk_overlap}
                min={0}
                max={500}
                step={10}
                suffix=" tokens"
                onChange={(value) => setForm({ ...form, chunk_overlap: value })}
              />
              <RangeField
                label="Sources per answer"
                description="Passages sent to the model. More sources improve recall and cost more tokens."
                value={form.retrieval_top_k}
                min={1}
                max={20}
                step={1}
                onChange={(value) => setForm({ ...form, retrieval_top_k: value })}
              />
            </div>

            <div className="mt-6 border-t border-border/60 pt-5">
              <Toggle
                checked={form.rerank_enabled}
                onChange={(checked) => setForm({ ...form, rerank_enabled: checked })}
                label="Rerank sources"
                description="Reorder retrieved passages with a small ranking model before the answer is written."
              />
            </div>
          </section>

          <section className="surface-card p-5 sm:p-6">
            <h2 className="text-sm font-semibold text-foreground">Privacy</h2>
            <ul className="mt-3 space-y-2 text-[13px] leading-relaxed text-muted">
              <li className="flex gap-2">
                <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-muted/60" />
                {settings.data.auth_mode === 'password'
                  ? 'Uploaded files, chats, and the vector index stay in the data volume on the server that runs this app.'
                  : "Uploaded files, chats, and the vector index stay in this app's local data folder."}
              </li>
              {settings.data.auth_mode === 'password' ? (
                <li className="flex gap-2">
                  <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-muted/60" />
                  This deployment asks for a password before the library or API opens.
                </li>
              ) : null}
              <li className="flex gap-2">
                <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-muted/60" />
                An API key you save here stays on this server. It is never sent back to the
                browser after you save it.
              </li>
              <li className="flex gap-2">
                <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-muted/60" />
                Only your question and the retrieved passages are sent to your AI provider
                when you ask.
              </li>
              <li className="flex gap-2">
                <span className="mt-[7px] h-1 w-1 shrink-0 rounded-full bg-muted/60" />
                Each provider applies its own pricing and data use terms to requests made
                with your key. Check your provider terms for sensitive files.
              </li>
            </ul>
          </section>
        </form>
      )}
    </div>
  )
}
