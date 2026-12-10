import {
  KeyRound,
  LibraryBig,
  LogOut,
  MessageSquare,
  MessageSquareText,
  Plus,
  Settings2,
} from 'lucide-react'
import { Link, NavLink, useNavigate } from 'react-router-dom'

import { Button } from '@/components/ui/button'
import { useConversations, useHealth, useLogout, useSettings } from '@/lib/queries'
import { cn } from '@/lib/utils'

import { Brand } from './Brand'

const navItems = [
  { to: '/chat', label: 'Chat', icon: MessageSquareText },
  { to: '/library', label: 'Library', icon: LibraryBig },
  { to: '/settings', label: 'Settings', icon: Settings2 },
]

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const navigate = useNavigate()
  const health = useHealth()
  const settings = useSettings()
  const conversations = useConversations()
  const logout = useLogout()
  const offline = health.isError || (health.data !== undefined && health.data.status !== 'ok')
  const showFooter =
    offline ||
    settings.data?.auth_mode === 'password' ||
    (settings.data !== undefined && !settings.data.api_key_set)

  return (
    <div className="flex h-full flex-col border-r border-border bg-surface">
      <div className="px-5 pt-6">
        <Brand onClick={onNavigate} />
        <Button
          variant="primary"
          className="mt-6 w-full justify-start"
          onClick={() => {
            onNavigate?.()
            navigate('/chat')
          }}
        >
          <Plus className="h-4 w-4" />
          New chat
        </Button>
      </div>

      <nav className="mt-6 space-y-1 px-3" aria-label="Main">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'group flex items-center gap-3 rounded-md px-3 py-3 text-sm font-medium transition-colors',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60',
                isActive
                  ? 'bg-surface-3 text-foreground shadow-[inset_2px_0_0_0_var(--primary)]'
                  : 'text-muted hover:bg-white/[0.035] hover:text-foreground',
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={cn(
                    'h-4.5 w-4.5 transition-colors',
                    isActive ? 'text-primary' : 'text-muted/80 group-hover:text-foreground',
                  )}
                />
                {label}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mt-7 flex min-h-0 flex-1 flex-col px-3">
        <div className="px-2 pb-2 text-[12px] font-medium text-muted/70">Recent chats</div>
        <div className="min-h-0 flex-1 space-y-0.5 overflow-y-auto pb-3">
          {conversations.isLoading ? (
            <p className="px-2 py-1.5 text-[12px] text-muted/60">Loading chats</p>
          ) : conversations.data && conversations.data.length > 0 ? (
            conversations.data.slice(0, 8).map((conversation) => (
              <Link
                key={conversation.id}
                to={`/chat/${conversation.id}`}
                onClick={onNavigate}
                className="group flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] text-muted transition-colors hover:bg-white/[0.035] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
              >
                <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-60" />
                <span className="truncate">{conversation.title}</span>
              </Link>
            ))
          ) : (
            <p className="px-2 py-1.5 text-[12px] leading-relaxed text-muted/60">
              No conversations yet.
            </p>
          )}
        </div>
      </div>

      {showFooter ? (
        <div className="border-t border-border px-4 py-3">
          <div className="space-y-1.5">
            {offline ? (
              <div className="flex items-center gap-2 px-2 py-1.5 text-[11px] font-medium text-danger">
                <span className="h-1.5 w-1.5 rounded-full bg-danger" />
                API offline
              </div>
            ) : null}
            {settings.data?.auth_mode === 'password' ? (
              <button
                type="button"
                onClick={() => logout.mutate()}
                disabled={logout.isPending}
                className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-[11px] font-medium text-muted transition-colors hover:bg-white/[0.035] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60 disabled:opacity-60"
              >
                <LogOut className="h-3.5 w-3.5" />
                {logout.isPending ? 'Signing out…' : 'Sign out'}
              </button>
            ) : null}
            {settings.data && !settings.data.api_key_set ? (
              <Link
                to="/settings"
                onClick={onNavigate}
                className="flex items-center gap-2 rounded-md border border-warning/15 bg-warning/[0.06] px-2.5 py-1.5 text-[11px] font-medium text-warning transition-colors hover:bg-warning/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-warning/50"
              >
                <KeyRound className="h-3 w-3" />
                API key needed
              </Link>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  )
}
