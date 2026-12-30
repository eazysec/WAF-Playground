// src/frontend/src/routes/WafEngines.tsx — Moteurs WAF (T-07-B)
// Données : GET /api/health
// États Watchdog : HEALTHY | DEGRADED | FAILED | UNKNOWN | STALE (heartbeat périmé)
// BlockingBanner si isolation FAILED ou UNKNOWN/STALE (pas sur DEGRADED = non-critique).

import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { BlockingBanner } from '@/components/app/BlockingBanner'
import { IsolationStatus } from '@/components/app/IsolationStatus'
import { WatchdogStatus, computeWatchdogState } from '@/components/app/WatchdogStatus'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'
import { simulatedHealth, simulatedHealthWatchdogFailed } from '@/fixtures/index'
import type { IsolationState } from '@/components/app/IsolationStatus'
import { IS_SIMULATED } from '@/lib/dataProvider'

interface HealthResponse {
  status: string
  version?: string
  watchdog?: {
    status: string
    last_heartbeat?: string | null
    causes?: string[]
  }
  isolation?: {
    status: string
    last_check?: string
    checks?: Array<{ name: string; result: string; timestamp?: string }>
  }
}

function mapIsolationState(status: string | undefined): IsolationState {
  if (status === 'HEALTHY' || status === 'DEGRADED') return 'pass'
  if (status === 'FAILED') return 'fail'
  return 'indeterminate'
}

export default function SecurityHealth() {
  const { t } = useTranslation('ui')

  // En mode simulated, on utilise le fixture nominal (HEALTHY)
  // La fixture avec Watchdog FAILED est utilisée dans les tests uniquement
  const healthState = useData<HealthResponse>(
    '/api/health',
    IS_SIMULATED ? simulatedHealth as unknown as HealthResponse : null,
  )

  if (healthState.status === 'loading') {
    return (
      <main className="flex-1 flex flex-col min-h-0" aria-busy="true">
        <div className="border-b border-[var(--color-border)] bg-[var(--color-bg-surface)] px-6 py-5 h-20 animate-pulse" />
        <div className="p-6 grid gap-5 lg:grid-cols-2">
          {[0, 1].map(i => <div key={i} className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />)}
        </div>
      </main>
    )
  }

  if (healthState.status === 'error') {
    return (
      <main className="flex-1 flex flex-col min-h-0">
        <div role="alert" className="m-6 rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
          <p className="font-semibold">{t('common.error')}</p>
          <p className="mt-1 text-[var(--color-text-secondary)]">{healthState.message}</p>
        </div>
      </main>
    )
  }

  const health = healthState.data
  const isolationState = mapIsolationState(health.isolation?.status)
  const isBlocking = isolationState !== 'pass'
  const watchdogState = computeWatchdogState(health.watchdog?.status ?? 'UNKNOWN')

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <PageHeader
        title={t('security.title')}
        subtitle={t('security.page_intro', {
          defaultValue: 'Surveille l\'état du watchdog et de l\'isolation réseau.',
        })}
        action={
          <Link to="/adapters" className="text-xs text-[var(--color-text-secondary)] underline hover:text-[var(--color-accent)]">
            {t('nav.lab_management')}
          </Link>
        }
      />

      <div className="p-6 space-y-5">
        {/* BlockingBanner si isolation non HEALTHY */}
        {isBlocking && (
          <BlockingBanner
            message={t('security.blocking_banner')}
            detail={health.isolation?.status}
          />
        )}

        <GridLayout cols="two">
          {/* État Watchdog */}
          <Panel title={t('security.watchdog_status')}>
            <WatchdogStatus
              state={watchdogState}
              causes={health.watchdog?.causes}
              allowedActions={watchdogState === 'HEALTHY' ? [] : ['waf adapter switch (CLI)']}
              lastHeartbeat={health.watchdog?.last_heartbeat}
            />
          </Panel>

          {/* État isolation */}
          <Panel title={t('security.isolation_status')}>
            <IsolationStatus state={isolationState} />

            {/* HEALTHY n'est jamais présenté comme preuve d'isolation */}
            {isolationState === 'pass' && (
              <p
                className="mt-3 text-xs text-[var(--color-text-secondary)]"
                data-testid="isolation-no-cert"
              >
                {t('security.isolation_not_certified')}
              </p>
            )}

            {/* Derniers contrôles */}
            {health.isolation?.checks && health.isolation.checks.length > 0 && (
              <div className="mt-4">
                <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)]">
                  {t('security.last_checks')}
                </p>
                <ul className="space-y-1">
                  {health.isolation.checks.map((check) => (
                    <li
                      key={check.name}
                      className="flex items-center justify-between rounded px-2.5 py-1.5 text-xs border border-[var(--color-border)]"
                      style={{ background: 'var(--color-bg-elevated)' }}
                    >
                      <span className="text-[var(--color-text-secondary)]">{check.name}</span>
                      <span className={
                        check.result === 'PASS'
                          ? 'text-[var(--color-sev-ok)]'
                          : 'text-[var(--color-sev-critical)]'
                      }>
                        {check.result}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Panel>
        </GridLayout>
      </div>
    </main>
  )
}

// Export de la fixture FAILED pour les tests
export { simulatedHealthWatchdogFailed }
