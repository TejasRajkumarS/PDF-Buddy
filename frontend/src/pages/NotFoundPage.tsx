import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

import { EmptyState } from '@/components/PageBits'

export function NotFoundPage() {
  return (
    <div className="mx-auto flex min-h-[70dvh] w-full max-w-3xl items-center px-5 py-10 sm:px-8">
      <EmptyState
        title="Page not found"
        description="That page does not exist. Go back to chat or open your library."
        className="w-full"
      >
        <Link
          to="/chat"
          className="inline-flex h-10 items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-background transition-colors hover:bg-primary-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to chat
        </Link>
      </EmptyState>
    </div>
  )
}
