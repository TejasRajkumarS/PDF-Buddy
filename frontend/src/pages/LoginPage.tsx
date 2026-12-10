import { Eye, EyeOff, FileText, Loader2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useLogin } from '@/lib/queries'

export function LoginPage() {
  const login = useLogin()
  const [password, setPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    if (!password || login.isPending) return
    setError(null)
    login.mutate(password, {
      onError: (failure) => {
        setError(failure instanceof Error ? failure.message : 'Sign in failed.')
      },
    })
  }

  return (
    <div className="grid min-h-dvh place-items-center px-5 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex items-center gap-3">
          <span
            aria-hidden="true"
            className="relative grid h-11 w-11 shrink-0 place-items-center overflow-hidden rounded-lg border border-border bg-surface-2 text-primary"
          >
            <FileText className="h-4.5 w-4.5" />
            <img
              src="/logo.png"
              alt=""
              draggable={false}
              onError={(event) => event.currentTarget.remove()}
              className="absolute inset-0 h-full w-full object-cover"
            />
          </span>
          <span>
            <h1 className="text-xl font-semibold tracking-tight text-foreground">PDF Buddy</h1>
            <p className="mt-0.5 text-[13px] text-muted">
              Sign in to open this document library.
            </p>
          </span>
        </div>

        <form onSubmit={handleSubmit} className="rounded-lg border border-border bg-surface p-6">
          <p className="text-[13px] leading-relaxed text-muted">
            This library is password-protected. Ask the person who runs it for the password.
          </p>

          <label
            htmlFor="password"
            className="mb-1.5 mt-5 block text-[13px] font-medium text-foreground"
          >
            Password
          </label>
          <div className="relative">
            <Input
              id="password"
              type={visible ? 'text' : 'password'}
              value={password}
              onChange={(event) => {
                setPassword(event.target.value)
                if (error) setError(null)
              }}
              autoFocus
              autoComplete="current-password"
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? 'password-error' : undefined}
              className="pr-11"
            />
            <button
              type="button"
              onClick={() => setVisible((current) => !current)}
              aria-label={visible ? 'Hide password' : 'Show password'}
              className="absolute right-1.5 top-1/2 grid h-8 w-8 -translate-y-1/2 place-items-center rounded-lg text-muted transition-colors hover:bg-white/[0.05] hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/60"
            >
              {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>

          {error ? (
            <p id="password-error" role="alert" className="mt-2 text-[12px] leading-relaxed text-danger">
              {error}
            </p>
          ) : null}

          <Button
            type="submit"
            variant="primary"
            className="mt-5 w-full justify-center"
            disabled={!password || login.isPending}
          >
            {login.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            Open library
          </Button>
        </form>

        <p className="mt-4 text-[11px] leading-relaxed text-muted/60">
          Files are stored on this server. Questions and document excerpts are sent to the
          AI provider you pick in Settings to answer.
        </p>
      </div>
    </div>
  )
}
