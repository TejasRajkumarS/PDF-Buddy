import {
  ExternalLink,
  FileText,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
} from 'lucide-react'
import { useRef, useState, type DragEvent } from 'react'
import { toast } from 'sonner'

import { PageHeader } from '@/components/PageBits'
import { Button } from '@/components/ui/button'
import { Modal } from '@/components/ui/modal'
import {
  useDeleteDocument,
  useDocuments,
  useReprocessDocument,
  useSettings,
  useUploadDocument,
} from '@/lib/queries'
import type { DocumentItem } from '@/lib/types'
import { cn, formatBytes, formatDate } from '@/lib/utils'

const statusStyles: Record<string, { dot: string; text: string; label: string }> = {
  ready: { dot: 'bg-success', text: 'text-success', label: 'Ready' },
  failed: { dot: 'bg-danger', text: 'text-danger', label: 'Failed' },
  queued: { dot: 'bg-muted/60', text: 'text-muted', label: 'Queued' },
  processing: { dot: 'bg-primary', text: 'text-primary', label: 'Processing' },
}

interface DocumentCardProps {
  document: DocumentItem
  onDelete: (document: DocumentItem) => void
  onReprocess: (document: DocumentItem) => void
  reprocessing: boolean
}

function DocumentCard({ document, onDelete, onReprocess, reprocessing }: DocumentCardProps) {
  const busy = document.status === 'queued' || document.status === 'processing'
  const status = statusStyles[document.status] ?? statusStyles.queued

  return (
    <div className="border-b border-border/60 last:border-b-0">
      <div className="flex items-center gap-3 px-4 py-3.5 sm:gap-4">
        <div className="hidden h-9 w-9 shrink-0 place-items-center rounded-md border border-border bg-surface-2 text-primary sm:grid">
          <FileText className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <div
            className="line-clamp-2 break-all text-sm font-medium text-foreground sm:block sm:truncate"
            title={document.filename}
          >
            {document.filename}
          </div>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11px] text-muted">
            <span>
              {document.page_count || 0} {document.page_count === 1 ? 'page' : 'pages'}
            </span>
            <span aria-hidden="true">·</span>
            <span>{formatBytes(document.size_bytes)}</span>
            <span aria-hidden="true">·</span>
            <span>{formatDate(document.created_at)}</span>
            <span
              className={cn(
                'inline-flex items-center gap-1.5 font-medium sm:hidden',
                status.text,
              )}
            >
              <span
                className={cn(
                  'h-1.5 w-1.5 rounded-full',
                  status.dot,
                  document.status === 'processing' && 'animate-pulse',
                )}
              />
              {status.label}
            </span>
          </div>
        </div>
        <span
          className={cn(
            'hidden shrink-0 items-center gap-1.5 text-[11px] font-medium sm:inline-flex',
            status.text,
          )}
        >
          <span
            className={cn(
              'h-1.5 w-1.5 rounded-full',
              status.dot,
              document.status === 'processing' && 'animate-pulse',
            )}
          />
          {status.label}
        </span>
        <div className="flex shrink-0 items-center gap-0.5">
          <a
            href={`/api/documents/${document.id}/file`}
            target="_blank"
            rel="noreferrer"
            aria-label={`Open ${document.filename}`}
            title="Open file"
            className="rounded-md p-2.5 text-muted/60 transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
          >
            <ExternalLink className="h-4 w-4" />
          </a>
          {document.status === 'failed' ? (
            <button
              type="button"
              aria-label={`Retry ${document.filename}`}
              disabled={reprocessing}
              onClick={() => onReprocess(document)}
              className="rounded-md p-2.5 text-muted/60 transition-colors hover:bg-primary/10 hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:opacity-40"
            >
              <RefreshCw className={cn('h-4 w-4', reprocessing && 'animate-spin')} />
            </button>
          ) : null}
          <button
            type="button"
            aria-label={`Delete ${document.filename}`}
            disabled={busy}
            onClick={() => onDelete(document)}
            className="rounded-md p-2.5 text-muted/60 transition-colors hover:bg-danger/10 hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-danger/50 disabled:opacity-30"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {document.status === 'processing' ? (
        <div className="mx-4 mb-3 h-1 overflow-hidden rounded-full bg-surface-3">
          <div
            className="h-full rounded-full bg-primary transition-[width] duration-500"
            style={{ width: `${Math.max(6, Math.round(document.progress * 100))}%` }}
          />
        </div>
      ) : null}

      {document.status === 'failed' && document.error ? (
        <p className="mx-4 mb-3 line-clamp-2 rounded-lg border border-danger/15 bg-danger/[0.06] px-3 py-2 text-[12px] leading-relaxed text-danger/90">
          {document.error}
        </p>
      ) : null}
    </div>
  )
}

interface DropZoneProps {
  compact: boolean
  uploading: boolean
  dragging: boolean
  maxUploadMb: number
  onOpen: () => void
  onDragOver: (event: DragEvent<HTMLButtonElement>) => void
  onDragLeave: () => void
  onDrop: (event: DragEvent<HTMLButtonElement>) => void
}

function DropZone({
  compact,
  uploading,
  dragging,
  maxUploadMb,
  onOpen,
  onDragOver,
  onDragLeave,
  onDrop,
}: DropZoneProps) {
  return (
    <button
      type="button"
      onClick={onOpen}
      onDragOver={onDragOver}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
      disabled={uploading}
      className={cn(
        'flex w-full items-center justify-center border border-dashed text-center transition-colors',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:cursor-wait',
        compact ? 'h-14 gap-2.5 rounded-md px-4 text-[13px]' : 'flex-col items-start rounded-lg px-5 py-6 text-left',
        dragging
          ? 'border-primary/60 bg-accent-deep/25'
          : 'border-border bg-surface/30 hover:border-primary/40 hover:bg-surface/60',
      )}
    >
      {uploading ? (
        <Loader2 className={cn('animate-spin text-primary', compact ? 'h-4 w-4' : 'h-5 w-5')} />
      ) : (
        <Upload className={cn('text-primary', compact ? 'h-4 w-4' : 'h-5 w-5')} />
      )}
      {compact ? (
        <span className="font-medium text-foreground">
          {uploading ? 'Uploading and starting to index...' : 'Drop files here to add them'}
        </span>
      ) : (
        <>
          <span className="mt-3 text-sm font-medium text-foreground">
            {uploading ? 'Uploading and starting to index...' : 'No documents yet'}
          </span>
          <span className="mt-1 text-xs text-muted">
            {uploading
              ? 'This can take a moment.'
              : 'Drop files here, or click to browse. PDF, scanned PDF (OCR), DOCX, XLSX, TXT, MD.'}
          </span>
          {!uploading ? (
            <span className="mt-1 font-mono text-[11px] text-muted/80">
              MAX {maxUploadMb} MB PER FILE
            </span>
          ) : null}
        </>
      )}
    </button>
  )
}

export function LibraryPage() {
  const settings = useSettings()
  const documents = useDocuments()
  const uploadDocument = useUploadDocument()
  const deleteDocument = useDeleteDocument()
  const reprocessDocument = useReprocessDocument()

  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<DocumentItem | null>(null)
  const [reprocessTarget, setReprocessTarget] = useState<DocumentItem | null>(null)

  const openPicker = () => inputRef.current?.click()

  const uploadFiles = async (files: FileList | File[]) => {
    const list = Array.from(files)
    if (list.length === 0 || uploading) return
    setUploading(true)
    for (const file of list) {
      try {
        await uploadDocument.mutateAsync({ file })
        toast.success(`${file.name} uploaded. Indexing started.`)
      } catch (error) {
        const message = error instanceof Error ? error.message : 'Upload failed'
        toast.error(`${file.name}: ${message}`)
      }
    }
    setUploading(false)
    if (inputRef.current) inputRef.current.value = ''
  }

  const handleDelete = () => {
    if (!deleteTarget) return
    deleteDocument.mutate(deleteTarget.id, {
      onSuccess: () => {
        toast.success(`Deleted "${deleteTarget.filename}"`)
        setDeleteTarget(null)
      },
      onError: (error) => {
        toast.error(error instanceof Error ? error.message : 'Could not delete the document')
      },
    })
  }

  const handleReprocess = (document: DocumentItem) => {
    setReprocessTarget(document)
    reprocessDocument.mutate(document.id, {
      onSuccess: () => {
        toast.success(`Re-indexing "${document.filename}"`)
        setReprocessTarget(null)
      },
      onError: (error) => {
        toast.error(error instanceof Error ? error.message : 'Could not reprocess the document')
        setReprocessTarget(null)
      },
    })
  }

  const dragHandlers = {
    onDragOver: (event: DragEvent<HTMLButtonElement>) => {
      event.preventDefault()
      setDragging(true)
    },
    onDragLeave: () => setDragging(false),
    onDrop: (event: DragEvent<HTMLButtonElement>) => {
      event.preventDefault()
      setDragging(false)
      void uploadFiles(event.dataTransfer.files)
    },
  }

  const maxUploadMb = settings.data?.max_upload_mb ?? 100
  const documentList = documents.data ?? []
  const totalPages = documentList.reduce(
    (total, document) => total + (document.page_count || 0),
    0,
  )
  const failedCount = documentList.filter((document) => document.status === 'failed').length
  const hasDocuments = documentList.length > 0

  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-8 sm:px-8 lg:py-10">
      <PageHeader
        title="Documents"
        description="Files available to search. PDF, Word, Excel, text, or Markdown."
        actions={
          <Button variant="primary" onClick={openPicker} disabled={uploading}>
            {uploading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            Upload documents
          </Button>
        }
      />

      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".pdf,.docx,.xlsx,.txt,.md"
        className="sr-only"
        onChange={(event) => {
          if (event.target.files) void uploadFiles(event.target.files)
        }}
      />

      {documents.isLoading ? (
        <p className="mt-8 text-sm text-muted" role="status">
          Loading documents...
        </p>
      ) : hasDocuments ? (
        <>
          <div className="mt-7 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px] text-muted">
            <span>
              {documentList.length} {documentList.length === 1 ? 'document' : 'documents'}
            </span>
            <span aria-hidden="true">·</span>
            <span>
              {totalPages} {totalPages === 1 ? 'page' : 'pages'}
            </span>
            {failedCount > 0 ? (
              <>
                <span aria-hidden="true">·</span>
                <span className="text-danger">{failedCount} failed</span>
              </>
            ) : null}
          </div>

          <div className="mt-3">
            <DropZone
              compact
              uploading={uploading}
              dragging={dragging}
              maxUploadMb={maxUploadMb}
              onOpen={openPicker}
              {...dragHandlers}
            />
          </div>

          <div className="mt-3 overflow-hidden rounded-lg border border-border bg-surface">
            {documentList.map((document) => (
              <DocumentCard
                key={document.id}
                document={document}
                onDelete={setDeleteTarget}
                onReprocess={handleReprocess}
                reprocessing={reprocessDocument.isPending && reprocessTarget?.id === document.id}
              />
            ))}
          </div>
        </>
      ) : (
        <div className="mt-6">
          <DropZone
            compact={false}
            uploading={uploading}
            dragging={dragging}
            maxUploadMb={maxUploadMb}
            onOpen={openPicker}
            {...dragHandlers}
          />
        </div>
      )}

      <Modal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        title="Delete document?"
        description={`"${deleteTarget?.filename ?? ''}" and its indexed chunks will be removed. This cannot be undone.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={handleDelete}
              disabled={deleteDocument.isPending}
            >
              {deleteDocument.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
              Delete document
            </Button>
          </>
        }
      />
    </div>
  )
}
