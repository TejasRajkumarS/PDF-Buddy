import { cn } from '@/lib/utils'

interface ToggleProps {
  checked: boolean
  onChange: (checked: boolean) => void
  label: string
  description?: string
  disabled?: boolean
}

export function Toggle({ checked, onChange, label, description, disabled }: ToggleProps) {
  return (
    <div className="flex items-start justify-between gap-6">
      <div>
        <div className="text-sm font-medium text-foreground">{label}</div>
        {description ? (
          <p className="mt-0.5 text-[13px] leading-relaxed text-muted">{description}</p>
        ) : null}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          'mt-0.5 flex h-6 w-11 shrink-0 items-center rounded-md border p-0.5 transition-colors duration-200',
          'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background',
          'disabled:cursor-not-allowed disabled:opacity-50',
          checked ? 'border-primary bg-primary' : 'border-border bg-surface-3',
        )}
      >
        <span
          className={cn(
            'h-4.5 w-4.5 rounded-[3px] transition-transform duration-200',
            checked ? 'translate-x-[20px] bg-background' : 'translate-x-0 bg-muted',
          )}
        />
      </button>
    </div>
  )
}
