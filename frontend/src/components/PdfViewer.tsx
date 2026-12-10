import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import type { PDFDocumentLoadingTask, PDFDocumentProxy, RenderTask } from 'pdfjs-dist'

import type { Citation } from '@/lib/types'
import { cn } from '@/lib/utils'

interface PdfViewerProps {
  source: Citation | null
  pageCount?: number
  onClose: () => void
}

function isPdf(name: string | undefined): boolean {
  return Boolean(name && /\.pdf$/i.test(name))
}

function ToolbarButton({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string
  onClick?: () => void
  disabled?: boolean
  children: ReactNode
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      className={cn(
        'grid h-10 w-10 place-items-center rounded-md text-muted transition-colors',
        'hover:bg-white/[0.06] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60',
        'disabled:cursor-not-allowed disabled:opacity-35 disabled:hover:bg-transparent disabled:hover:text-muted',
      )}
    >
      {children}
    </button>
  )
}

export function PdfViewer({ source, pageCount, onClose }: PdfViewerProps) {
  const [page, setPage] = useState(() =>
    source?.page && source.page > 0 ? source.page : 1,
  )
  const [zoom, setZoom] = useState(1)
  const [numPages, setNumPages] = useState(0)
  const [containerWidth, setContainerWidth] = useState(0)
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [rendering, setRendering] = useState(false)
  const [message, setMessage] = useState('')

  const documentRef = useRef<PDFDocumentProxy | null>(null)
  const loadingTaskRef = useRef<PDFDocumentLoadingTask | null>(null)
  const renderTaskRef = useRef<RenderTask | null>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  const documentId = source?.document_id
  const documentName = source?.document_name ?? 'Document'
  const pdf = isPdf(documentName)
  const fileUrl = documentId ? `/api/documents/${documentId}/file` : undefined
  const totalPages = numPages || pageCount || 0

  useEffect(() => {
    if (!source) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      document.body.style.overflow = previousOverflow
    }
  }, [source, onClose])

  useEffect(() => {
    if (!documentId || !pdf || !fileUrl) return
    const element = containerRef.current
    if (!element) return
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width
      if (width) setContainerWidth(width)
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [documentId, pdf, fileUrl])

  useEffect(() => {
    if (!documentId || !pdf || !fileUrl) return
    let cancelled = false

    void (async () => {
      try {
        const pdfjs = await import('pdfjs-dist')
        const worker = await import('pdfjs-dist/build/pdf.worker.min.mjs?url')
        pdfjs.GlobalWorkerOptions.workerSrc = worker.default

        const task = pdfjs.getDocument({ url: fileUrl })
        loadingTaskRef.current = task
        const document = await task.promise
        if (cancelled) return
        documentRef.current = document
        setNumPages(document.numPages)
        setPage((current) => Math.min(current, document.numPages))
        setStatus('ready')
      } catch (error) {
        if (cancelled) return
        setStatus('error')
        setMessage(
          error instanceof Error
            ? error.message
            : 'This PDF could not be opened. Try downloading it instead.',
        )
      }
    })()

    return () => {
      cancelled = true
      renderTaskRef.current?.cancel()
      renderTaskRef.current = null
      void loadingTaskRef.current?.destroy()
      loadingTaskRef.current = null
      documentRef.current = null
    }
  }, [documentId, pdf, fileUrl])

  useEffect(() => {
    const document = documentRef.current
    if (status !== 'ready' || !document || !containerWidth) return

    let cancelled = false
    setRendering(true)

    void (async () => {
      try {
        const pdfPage = await document.getPage(page)
        if (cancelled) return

        const base = pdfPage.getViewport({ scale: 1 })
        const available = Math.max(containerWidth - 48, 240)
        const scale = (available / base.width) * zoom
        const viewport = pdfPage.getViewport({ scale })
        const outputScale = window.devicePixelRatio || 1
        const canvas = canvasRef.current
        const context = canvas?.getContext('2d')
        if (!canvas || !context) return

        canvas.width = Math.floor(viewport.width * outputScale)
        canvas.height = Math.floor(viewport.height * outputScale)
        canvas.style.width = `${Math.floor(viewport.width)}px`
        canvas.style.height = `${Math.floor(viewport.height)}px`

        const task = pdfPage.render({
          canvas: null,
          canvasContext: context,
          viewport,
          transform:
            outputScale !== 1 ? [outputScale, 0, 0, outputScale, 0, 0] : undefined,
        })
        renderTaskRef.current = task
        await task.promise
        if (!cancelled) setRendering(false)
      } catch (error) {
        if (cancelled) return
        if ((error as { name?: string }).name === 'RenderingCancelledException') {
          return
        }
        setStatus('error')
        setMessage(
          error instanceof Error
            ? error.message
            : 'This page could not be rendered. Try downloading the file instead.',
        )
        setRendering(false)
      }
    })()

    return () => {
      cancelled = true
      renderTaskRef.current?.cancel()
      renderTaskRef.current = null
    }
  }, [status, page, zoom, containerWidth])

  const previous = () => setPage((current) => Math.max(1, current - 1))
  const next = () =>
    setPage((current) => (totalPages ? Math.min(totalPages, current + 1) : current + 1))
  const atEnd = Boolean(totalPages && page >= totalPages)

  return createPortal(
    <AnimatePresence>
      {source ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-2 sm:p-6">
          <motion.button
            type="button"
            aria-label="Close viewer"
            className="absolute inset-0 cursor-default bg-black/75"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            onClick={onClose}
          />
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label={`${documentName} preview`}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 4 }}
            transition={{ duration: 0.15, ease: 'easeOut' }}
            className="panel-flat relative z-10 flex h-[calc(100dvh-1rem)] w-full max-w-6xl flex-col overflow-hidden rounded-lg sm:h-[calc(100dvh-3rem)]"
          >
            <div className="flex h-14 shrink-0 items-center gap-2 border-b border-border/60 px-3 sm:gap-3 sm:px-4">
              <FileText className="h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <div className="truncate text-[13px] font-medium text-foreground">
                  {documentName}
                </div>
                <div className="text-[11px] text-muted">
                  {pdf ? `Page ${page}${totalPages ? ` of ${totalPages}` : ''}` : 'Document preview'}
                </div>
              </div>

              {pdf ? (
                <div className="flex items-center gap-0.5">
                  <ToolbarButton label="Previous page" onClick={previous} disabled={page <= 1}>
                    <ChevronLeft className="h-4 w-4" />
                  </ToolbarButton>
                  <ToolbarButton label="Next page" onClick={next} disabled={atEnd}>
                    <ChevronRight className="h-4 w-4" />
                  </ToolbarButton>
                  <div className="mx-1 hidden h-5 w-px bg-border/60 sm:block" />
                  <div className="hidden items-center gap-0.5 sm:flex">
                    <ToolbarButton
                      label="Zoom out"
                      onClick={() => setZoom((current) => Math.max(0.5, current - 0.25))}
                      disabled={zoom <= 0.5}
                    >
                      <ZoomOut className="h-4 w-4" />
                    </ToolbarButton>
                    <ToolbarButton
                      label="Zoom in"
                      onClick={() => setZoom((current) => Math.min(2.5, current + 0.25))}
                      disabled={zoom >= 2.5}
                    >
                      <ZoomIn className="h-4 w-4" />
                    </ToolbarButton>
                  </div>
                </div>
              ) : null}

              <div className="flex items-center gap-0.5 border-l border-border/60 pl-1 sm:pl-2">
                {fileUrl ? (
                  <>
                    <a
                      href={fileUrl}
                      target="_blank"
                      rel="noreferrer"
                      aria-label="Open in a new tab"
                      title="Open in a new tab"
                      className="grid h-10 w-10 place-items-center rounded-md text-muted transition-colors hover:bg-white/[0.06] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                    >
                      <ExternalLink className="h-4 w-4" />
                    </a>
                    <a
                      href={`${fileUrl}?download=1`}
                      aria-label="Download file"
                      title="Download file"
                      className="grid h-10 w-10 place-items-center rounded-md text-muted transition-colors hover:bg-white/[0.06] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                    >
                      <Download className="h-4 w-4" />
                    </a>
                  </>
                ) : null}
                <ToolbarButton label="Close viewer" onClick={onClose}>
                  <X className="h-4 w-4" />
                </ToolbarButton>
              </div>
            </div>

            <div
              ref={containerRef}
              className="relative min-h-0 flex-1 overflow-auto bg-surface"
            >
              {pdf && fileUrl ? (
                <>
                  <div className="flex min-h-full justify-center p-6">
                    <canvas
                      ref={canvasRef}
                      className={cn(
                        'my-auto h-auto max-w-none rounded-[3px] bg-white',
                        status !== 'ready' && 'invisible',
                      )}
                    />
                  </div>
                  {status === 'loading' ? (
                    <div className="absolute inset-0 grid place-items-center bg-surface/70">
                      <div className="flex items-center gap-2 rounded-md border border-border bg-surface-2 px-3 py-1.5 text-[12px] text-muted">
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
                        Opening PDF
                      </div>
                    </div>
                  ) : null}
                  {rendering && status === 'ready' ? (
                    <div className="absolute right-4 top-4 flex items-center gap-2 rounded-md border border-border bg-surface-2 px-2.5 py-1 text-[11px] text-muted">
                      <Loader2 className="h-3 w-3 animate-spin text-primary" />
                      Rendering
                    </div>
                  ) : null}
                  {status === 'error' ? (
                    <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-surface p-8 text-center">
                      <AlertCircle className="h-6 w-6 text-danger" />
                      <p className="max-w-sm text-sm leading-relaxed text-muted">{message}</p>
                      <a
                        href={`${fileUrl}?download=1`}
                        className="inline-flex items-center gap-2 rounded-lg border border-primary/25 bg-primary/10 px-3 py-2 text-[12px] font-medium text-primary transition-colors hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download file
                      </a>
                    </div>
                  ) : null}
                </>
              ) : (
                <div className="flex h-full flex-col items-center justify-center gap-4 p-8 text-center">
                  <FileText className="h-6 w-6 text-muted" aria-hidden="true" />
                  <p className="max-w-sm text-sm leading-relaxed text-muted">
                    Preview is available for PDFs. Open or download this file to read it.
                  </p>
                  {fileUrl ? (
                    <div className="flex flex-wrap justify-center gap-2">
                      <a
                        href={fileUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-2 px-3 py-2 text-[12px] font-medium text-foreground transition-colors hover:border-primary/30 hover:bg-surface-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        Open file
                      </a>
                      <a
                        href={`${fileUrl}?download=1`}
                        className="inline-flex items-center gap-2 rounded-lg border border-primary/25 bg-primary/10 px-3 py-2 text-[12px] font-medium text-primary transition-colors hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </a>
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          </motion.div>
        </div>
      ) : null}
    </AnimatePresence>,
    document.body,
  )
}
