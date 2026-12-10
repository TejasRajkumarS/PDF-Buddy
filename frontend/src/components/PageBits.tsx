import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

interface PageHeaderProps {
  title: string
  description?: string
  actions?: ReactNode
  className?: string
}

export function PageHeader({ title, description, actions, className }: PageHeaderProps) {
  return (
    <header className={cn('flex flex-wrap items-end justify-between gap-4', className)}>
      <div className="min-w-0">
        <h1 className="text-balance text-[22px] font-semibold tracking-tight text-foreground">
          {title}
        </h1>
        {description ? (
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-muted">{description}</p>
        ) : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </header>
  )
}

interface EmptyStateProps {
  title: string
  description: string
  children?: ReactNode
  className?: string
}

export function EmptyState({ title, description, children, className }: EmptyStateProps) {
  return (
    <div className={cn('rounded-lg border border-border bg-surface px-5 py-6', className)}>
      <h2 className="text-base font-semibold text-foreground">{title}</h2>
      <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-muted">{description}</p>
      {children ? <div className="mt-5">{children}</div> : null}
    </div>
  )
}
