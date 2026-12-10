import { FileText } from 'lucide-react'
import { Link } from 'react-router-dom'

import { cn } from '@/lib/utils'

export function Brand({ compact, onClick }: { compact?: boolean; onClick?: () => void }) {
  return (
    <Link
      to="/chat"
      onClick={onClick}
      className="flex items-center gap-2.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 focus-visible:ring-offset-4 focus-visible:ring-offset-background"
    >
      <span
        aria-hidden="true"
        className={cn(
          'relative grid shrink-0 place-items-center overflow-hidden rounded-md border border-border bg-surface-2 text-primary',
          compact ? 'h-8 w-8' : 'h-9 w-9',
        )}
      >
        <FileText className="h-4 w-4" />
        <img
          src="/logo.png"
          alt=""
          draggable={false}
          onError={(event) => event.currentTarget.remove()}
          className="absolute inset-0 h-full w-full object-cover"
        />
      </span>
      <span className="min-w-0 text-[15px] font-semibold tracking-tight text-foreground">
        PDF Buddy
      </span>
    </Link>
  )
}
