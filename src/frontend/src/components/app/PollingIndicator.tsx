// src/frontend/src/components/app/PollingIndicator.tsx
// Indicateur de polling adaptatif — partagé entre LiveMonitor et Campaigns.
// Réutilise les clés i18n live_monitor.polling_* et common.last_refresh.

import { useTranslation } from 'react-i18next'
import type { PollingStatus } from '@/hooks/usePolling'

export function PollingIndicator({
  pollingStatus,
  backoffDelay,
  lastRefresh,
}: {
  pollingStatus: PollingStatus | string
  backoffDelay: number
  lastRefresh: Date | null
}) {
  const { t } = useTranslation('ui')

  const label =
    pollingStatus === 'paused'
      ? t('live_monitor.polling_paused')
      : pollingStatus === 'backoff'
      ? t('live_monitor.polling_backoff')
      : t('live_monitor.polling_active')

  return (
    <div className="flex flex-col items-end gap-0.5" data-testid="polling-indicator">
      <span
        className={`text-xs ${
          pollingStatus === 'backoff'
            ? 'text-[var(--color-sev-medium)]'
            : pollingStatus === 'paused'
            ? 'text-[var(--color-text-secondary)]'
            : 'text-[var(--color-sev-ok)]'
        }`}
        data-testid="polling-status-label"
      >
        {label}
      </span>
      {pollingStatus === 'backoff' && backoffDelay > 0 && (
        <span className="text-xs text-[var(--color-text-secondary)]" data-testid="backoff-delay">
          {t('common.data_pending')} ({backoffDelay / 1000}s)
        </span>
      )}
      {lastRefresh && (
        <span className="text-xs text-[var(--color-text-secondary)]" data-testid="last-refresh">
          {t('common.last_refresh', { time: lastRefresh.toLocaleTimeString() })}
        </span>
      )}
    </div>
  )
}
