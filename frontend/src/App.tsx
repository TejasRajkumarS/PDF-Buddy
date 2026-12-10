import { useQueryClient } from '@tanstack/react-query'
import { Loader2, RefreshCw } from 'lucide-react'
import { useEffect } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import { AppShell } from '@/components/layout/AppShell'
import { Button } from '@/components/ui/button'
import { queryKeys, useAuthSession } from '@/lib/queries'
import { ChatPage } from '@/pages/ChatPage'
import { LibraryPage } from '@/pages/LibraryPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { SettingsPage } from '@/pages/SettingsPage'

function BootScreen() {
  return (
    <div className="grid min-h-dvh place-items-center px-5">
      <div className="flex items-center gap-3 text-sm text-muted">
        <Loader2 className="h-4 w-4 animate-spin text-primary" />
        Opening your library
      </div>
    </div>
  )
}

function BootError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="grid min-h-dvh place-items-center px-5">
      <div className="panel-flat w-full max-w-sm rounded-lg p-6">
        <p className="text-sm font-semibold text-foreground">The API is not reachable</p>
        <p className="mt-2 text-[13px] leading-relaxed text-muted">{message}</p>
        <Button className="mt-4 justify-center" onClick={onRetry}>
          <RefreshCw className="h-4 w-4" />
          Try again
        </Button>
      </div>
    </div>
  )
}

export default function App() {
  const session = useAuthSession()
  const queryClient = useQueryClient()

  useEffect(() => {
    const onUnauthorized = () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.auth })
    }
    window.addEventListener('pdfbuddy:unauthorized', onUnauthorized)
    return () => window.removeEventListener('pdfbuddy:unauthorized', onUnauthorized)
  }, [queryClient])

  if (session.isPending) return <BootScreen />

  if (session.isError) {
    return (
      <BootError
        message={
          session.error instanceof Error
            ? session.error.message
            : 'The API did not answer. Check that the backend is running.'
        }
        onRetry={() => void session.refetch()}
      />
    )
  }

  if (!session.data?.authenticated) return <LoginPage />

  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Navigate to="/chat" replace />} />
        <Route path="chat" element={<ChatPage />} />
        <Route path="chat/:conversationId" element={<ChatPage />} />
        <Route path="library" element={<LibraryPage />} />
        <Route path="collections" element={<Navigate to="/library" replace />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
