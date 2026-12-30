// src/frontend/src/components/app/WatchdogStatus.tsx — État du Watchdog (T-07-B)
// États distincts : HEALTHY | DEGRADED | FAILED | UNKNOWN | STALE (heartbeat périmé)
// DEGRADED = contrôle non-critique en échec, non-bloquant.
// HEALTHY n'est jamais présenté comme preuve d'isolation (spec T-07-B).

import { useTranslation } from 'react-i18next'
import { ShieldCheck, ShieldX, ShieldAlert, ShieldQuestion } from 'lucide-react'
import { cn } from '@/lib/utils'

export type WatchdogState = 'HEALTHY' | 'DEGRADED' | 'FAILED' | 'UNKNOWN' | 'STALE'

/** Convertit le statut brut renvoyé par le backend en WatchdogState typé.
 *  Le backend est la seule source de vérité pour l'évaluation de l'état
 *  (y compris la détection de péremption du heartbeat via _STALE_THRESHOLD_S).
 */
export function computeWatchdogState(status: string): WatchdogState {
  if (status === 'HEALTHY' || status === 'DEGRADED' || status === 'FAILED' || status === 'STALE') return status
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

  const isBlocking = state !== 'HEALTHY' && state !== 'DEGRADED'

  const config = {
    HEALTHY: {
      icon: ShieldCheck,
      labelKey: 'security.watchdog_status',
      colorClass: 'text-[var(--color-sev-ok)]',
      bgClass: 'bg-green-950/30 border-green-800/40',
      statusLabel: 'HEALTHY',
    },
    DEGRADED: {
      icon: ShieldAlert,
      labelKey: 'security.watchdog_degraded',
      colorClass: 'text-yellow-400',
      bgClass: 'bg-yellow-950/30 border-yellow-800/40',
      statusLabel: 'DEGRADED',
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
