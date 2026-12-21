// src/frontend/src/components/app/WatchdogStatus.tsx — État du Watchdog (T-07-B)
// États distincts : HEALTHY | FAILED | UNKNOWN | STALE (heartbeat périmé)
// HEALTHY n'est jamais présenté comme preuve d'isolation (spec T-07-B).

import { useTranslation } from 'react-i18next'
import { ShieldCheck, ShieldX, ShieldAlert, ShieldQuestion } from 'lucide-react'
import { cn } from '@/lib/utils'

export type WatchdogState = 'HEALTHY' | 'FAILED' | 'UNKNOWN' | 'STALE'

/** Seuil de péremption du heartbeat : 2 minutes. */
export const STALE_THRESHOLD_MS = 2 * 60 * 1000

/** Calcule l'état effectif du Watchdog depuis le status brut et le dernier heartbeat. */
export function computeWatchdogState(
  status: string,
  lastHeartbeat: string | null | undefined,
): WatchdogState {
  if (status === 'FAILED') return 'FAILED'
  if (status === 'HEALTHY') {
    if (lastHeartbeat) {
      const age = Date.now() - new Date(lastHeartbeat).getTime()
      if (age > STALE_THRESHOLD_MS) return 'STALE'
    }
    return 'HEALTHY'
  }
  return 'UNKNOWN'
}

interface WatchdogStatusProps {
  state: WatchdogState
  causes?: readonly string[]
  allowedActions?: readonly string[]
  lastHeartbeat?: string | null
  className?: string
}

export function WatchdogStatus({
  state,
  causes,
  allowedActions,
  lastHeartbeat,
  className,
}: WatchdogStatusProps) {
  const { t } = useTranslation('ui')

  const isBlocking = state !== 'HEALTHY'

  const config = {
    HEALTHY: {
      icon: ShieldCheck,
      labelKey: 'security.watchdog_status',
      colorClass: 'text-[var(--color-sev-ok)]',
      bgClass: 'bg-green-950/30 border-green-800/40',
      statusLabel: 'HEALTHY',
    },
    FAILED: {
      icon: ShieldX,
      labelKey: 'security.watchdog_failed',
      colorClass: 'text-[var(--color-sev-critical)]',
      bgClass: 'bg-red-950/60 border-red-700/60',
      statusLabel: 'FAILED',
    },
    UNKNOWN: {
      icon: ShieldQuestion,
      labelKey: 'security.watchdog_unknown',
      colorClass: 'text-[var(--color-sev-high)]',
      bgClass: 'bg-orange-950/40 border-orange-800/40',
      statusLabel: 'UNKNOWN',
    },
    STALE: {
      icon: ShieldAlert,
      labelKey: 'security.heartbeat_stale',
      colorClass: 'text-[var(--color-sev-high)]',
      bgClass: 'bg-orange-950/40 border-orange-800/40',
      statusLabel: 'STALE',
    },
  } as const

  const { icon: Icon, colorClass, bgClass } = config[state]

  return (
    <div
      role={isBlocking ? 'alert' : 'status'}
      aria-live={isBlocking ? 'assertive' : 'polite'}
      data-testid="watchdog-status"
      data-state={state}
      className={cn(
        'rounded-md border px-4 py-3 text-sm',
        colorClass,
        bgClass,
        className,
      )}
    >
      <div className="flex items-center gap-2 font-semibold">
        <Icon size={16} aria-hidden="true" className="shrink-0" />
        <span>
          {t('security.watchdog_status')} : <span data-testid="watchdog-state-label">{config[state].statusLabel}</span>
        </span>
        {lastHeartbeat && (
          <span className="ml-auto text-xs font-normal text-[var(--color-text-secondary)]">
            {new Date(lastHeartbeat).toLocaleTimeString()}
          </span>
        )}
      </div>

      {causes && causes.length > 0 && (
        <div className="mt-2">
          <p className="text-xs font-medium uppercase tracking-wide opacity-70">
            {t('security.blocking_causes')}
          </p>
          <ul className="mt-1 list-disc pl-4 text-xs space-y-0.5">
            {causes.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      )}

      {allowedActions && allowedActions.length > 0 && (
        <div className="mt-2">
          <p className="text-xs font-medium uppercase tracking-wide opacity-70">
            {t('security.allowed_actions')}
          </p>
          <ul className="mt-1 list-disc pl-4 text-xs space-y-0.5">
            {allowedActions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
