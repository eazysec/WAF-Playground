// src/frontend/src/routes/WafEngines.tsx — Security & Health (T-07-B)
// Données : GET /api/health
// États Watchdog : HEALTHY | FAILED | UNKNOWN | STALE (heartbeat périmé)
// BlockingBanner si isolation non HEALTHY.

import { Link } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { useData } from '@/hooks/useData'
import { BlockingBanner } from '@/components/app/BlockingBanner'
import { IsolationStatus } from '@/components/app/IsolationStatus'
import { WatchdogStatus, computeWatchdogState } from '@/components/app/WatchdogStatus'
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
  if (status === 'HEALTHY') return 'pass'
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
      <main className="flex-1 p-6" aria-busy="true">
        <div className="space-y-4 animate-pulse">
          {[...Array(2)].map((_, i) => (
            <div key={i} className="h-20 rounded-md bg-[var(--color-bg-elevated)]" />
          ))}
        </div>
      </main>
    )
  }

  if (healthState.status === 'error') {
    return (
      <main className="flex-1 p-6">
        <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
          <p className="font-semibold">{t('common.error')}</p>
          <p className="mt-1 text-[var(--color-text-secondary)]">{healthState.message}</p>
        </div>
      </main>
    )
  }

  const health = healthState.data
  const isolationState = mapIsolationState(health.isolation?.status)
  const isBlocking = isolationState !== 'pass'
  const watchdogState = computeWatchdogState(
    health.watchdog?.status ?? 'UNKNOWN',
    health.watchdog?.last_heartbeat,
  )

  return (
    <main className="flex-1 p-6 space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
          {t('security.title')}
        </h1>
        <p className="mt-2 text-sm text-[var(--color-text-secondary)]" data-testid="engines-intro">
          {t('security.page_intro', {
            defaultValue:
              "Surveille l'état du watchdog et de l'isolation réseau du lab. Un watchdog HEALTHY est requis pour lancer une campagne. Pour configurer le moteur WAF ou consulter les scénarios, rendez-vous dans",
          })}
          {' '}
          <Link to="/adapters" className="underline text-[var(--color-accent)]">
            {t('nav.lab_management')}
          </Link>.
        </p>
      </div>

      {/* BlockingBanner si isolation non HEALTHY */}
      {isBlocking && (
        <BlockingBanner
          message={t('security.blocking_banner')}
          detail={health.isolation?.status}
        />
      )}

      {/* État Watchdog */}
      <section aria-label={t('security.watchdog_status')}>
        <h2 className="mb-2 text-sm font-semibold text-[var(--color-text-primary)]">
          {t('security.watchdog_status')}
        </h2>
        <WatchdogStatus
          state={watchdogState}
          causes={health.watchdog?.causes}
          allowedActions={watchdogState === 'HEALTHY' ? [] : ['waf adapter switch (CLI)']}
          lastHeartbeat={health.watchdog?.last_heartbeat}
        />
      </section>

      {/* État isolation */}
      <section aria-label={t('security.isolation_status')}>
        <h2 className="mb-2 text-sm font-semibold text-[var(--color-text-primary)]">
          {t('security.isolation_status')}
        </h2>
        <IsolationStatus state={isolationState} />

        {/* HEALTHY n'est jamais présenté comme preuve d'isolation */}
        {isolationState === 'pass' && (
          <p
            className="mt-2 text-xs text-[var(--color-text-secondary)]"
            data-testid="isolation-no-cert"
          >
            {t('security.isolation_not_certified')}
          </p>
        )}

        {/* Derniers contrôles */}
        {health.isolation?.checks && health.isolation.checks.length > 0 && (
          <div className="mt-3">
            <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-secondary)]">
              {t('security.last_checks')}
            </p>
            <ul className="mt-1 space-y-1">
              {health.isolation.checks.map((check) => (
                <li
                  key={check.name}
                  className="flex items-center justify-between rounded px-2 py-1 text-xs border border-[var(--color-border)]"
                >
                  <span>{check.name}</span>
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
      </section>
    </main>
  )
}

// Export de la fixture FAILED pour les tests
export { simulatedHealthWatchdogFailed }
