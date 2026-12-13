import { ShieldCheck, ShieldX, ShieldAlert } from 'lucide-react'
import { cn } from '@/lib/utils'

export type IsolationState = 'pass' | 'fail' | 'indeterminate'

interface IsolationStatusProps {
  state: IsolationState
  /** Message de détail optionnel */
  detail?: string
  className?: string
}

const STATE_CONFIG = {
  pass: {
    label: 'Isolation : PASS',
    icon: ShieldCheck,
    colorClass: 'text-[var(--color-sev-ok)]',
    bgClass: 'bg-green-950/30 border-green-800/40',
  },
  fail: {
    label: 'Isolation : FAIL — Composants vulnérables bloqués',
    icon: ShieldX,
    colorClass: 'text-[var(--color-sev-critical)]',
    bgClass: 'bg-red-950/60 border-red-700/60',
  },
  indeterminate: {
    label: 'Isolation : INDÉTERMINÉ — Traité comme FAIL',
    icon: ShieldAlert,
    colorClass: 'text-[var(--color-sev-high)]',
    bgClass: 'bg-orange-950/40 border-orange-800/40',
  },
}

/**
 * IsolationStatus — indicateur d'état d'isolation de la VM.
 * En cas de FAIL ou INDÉTERMINÉ : composant bloquant (rôle "alert").
 */
export function IsolationStatus({ state, detail, className }: IsolationStatusProps) {
  const config = STATE_CONFIG[state]
  const Icon = config.icon
  const isBlocking = state !== 'pass'

  return (
    <div
      role={isBlocking ? 'alert' : 'status'}
      aria-live={isBlocking ? 'assertive' : 'polite'}
      className={cn(
        'flex items-center gap-2 rounded-md border px-3 py-2 text-sm font-medium',
        config.colorClass,
        config.bgClass,
        className,
      )}
    >
      <Icon size={16} aria-hidden="true" />
      <span>{config.label}</span>
      {detail && (
        <span className="text-xs font-normal opacity-80">— {detail}</span>
      )}
    </div>
  )
}
