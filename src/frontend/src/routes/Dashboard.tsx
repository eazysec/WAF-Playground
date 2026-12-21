// src/frontend/src/routes/Dashboard.tsx — Overview (T-07-B)
// Données : GET /api/health, GET /api/resets/status, GET /api/campaigns, GET /api/adapters
// HEALTHY n'est pas présenté comme preuve d'isolation (spec T-07-B).

import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Search, BarChart2, BookOpen, FileText, AlertTriangle } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { IsolationStatus } from '@/components/app/IsolationStatus'
import { WatchdogStatus, computeWatchdogState } from '@/components/app/WatchdogStatus'
import { BlockingBanner } from '@/components/app/BlockingBanner'
import {
  simulatedHealth,
  simulatedCampaigns,
  simulatedAdapters,
} from '@/fixtures/index'
import type { IsolationState } from '@/components/app/IsolationStatus'

// ── Types réponse API ─────────────────────────────────────────────────────────

interface HealthResponse {
  status: string
  version?: string
  watchdog?: { status: string; last_heartbeat?: string | null; causes?: string[] }
  isolation?: { status: string; last_check?: string }
}

interface AdapterListResponse {
  items: Array<{ id: string; name: string; version?: string; adapter_type?: string; status?: string }>
  total: number
}

interface CampaignRun {
  id: string
  status: string
  metrics?: {
    recall_det?: number | null
    fpr_det?: number | null
    na_reason?: string | null
  } | null
  data_completeness?: string
}

interface Campaign {
  id: string
  name: string
  status: string
  created_at?: string
  runs?: CampaignRun[]
}

interface CampaignListResponse {
  items: Campaign[]
  total: number
}

interface ResetsStatusResponse {
  disk_usage_pct?: number
  storage_ok?: boolean
}

// ── Seuils quota disque ───────────────────────────────────────────────────────
const DISK_WARN_PCT = 70
const DISK_CRIT_PCT = 90

function mapIsolationState(status: string | undefined): IsolationState {
  if (status === 'HEALTHY') return 'pass'
  if (status === 'FAILED') return 'fail'
  return 'indeterminate'
}

// ── Composant principal ───────────────────────────────────────────────────────

export default function Dashboard() {
  const { t } = useTranslation('ui')

  const healthState = useData<HealthResponse>('/api/health', simulatedHealth as unknown as HealthResponse)
  const adaptersState = useData<AdapterListResponse>(
    '/api/adapters',
    { items: simulatedAdapters.available.map(a => ({ id: a.id, name: a.name })), total: 2 },
  )
  const campaignsState = useData<CampaignListResponse>(
    '/api/campaigns',
    { items: simulatedCampaigns.items as unknown as Campaign[], total: simulatedCampaigns.items.length },
  )
  const resetsState = useData<ResetsStatusResponse>(
    '/api/resets/status',
    { disk_usage_pct: 42, storage_ok: true },
  )

  // ── Loading skeleton ─────────────────────────────────────────────────────────
  if (
    healthState.status === 'loading' ||
    adaptersState.status === 'loading' ||
    campaignsState.status === 'loading'
  ) {
    return (
      <main className="flex-1 p-6" aria-busy="true" aria-label={t('common.loading')}>
        <div className="space-y-4 animate-pulse">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="h-16 rounded-md bg-[var(--color-bg-elevated)]" />
          ))}
        </div>
      </main>
    )
  }

  // ── Erreur backend ───────────────────────────────────────────────────────────
  if (healthState.status === 'error') {
    return (
      <main className="flex-1 p-6">
        <div
          role="alert"
          className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
        >
          <p className="font-semibold">{t('common.error')}</p>
          <p className="mt-1 text-[var(--color-text-secondary)]">{healthState.message}</p>
        </div>
      </main>
    )
  }

  const health = healthState.data
  const adapters = adaptersState.status === 'ok' ? adaptersState.data : null
  const campaigns = campaignsState.status === 'ok' ? campaignsState.data : null
  const resets = resetsState.status === 'ok' ? resetsState.data : null

  const isolationState = mapIsolationState(health.isolation?.status)
  const isBlocking = isolationState !== 'pass'

  const watchdogState = computeWatchdogState(
    health.watchdog?.status ?? 'UNKNOWN',
    health.watchdog?.last_heartbeat,
  )
  const watchdogBlocking = watchdogState !== 'HEALTHY'

  const diskPct = resets?.disk_usage_pct ?? 0
  const diskWarning = diskPct >= DISK_WARN_PCT && diskPct < DISK_CRIT_PCT
  const diskCritical = diskPct >= DISK_CRIT_PCT

  return (
    <main className="flex-1 p-6 space-y-6">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('overview.title')}
      </h1>

      {/* Blocage isolation */}
      {isBlocking && (
        <BlockingBanner message={t('security.blocking_banner')} />
      )}

      {/* Blocage watchdog */}
      {watchdogBlocking && (
        <BlockingBanner
          message={`Watchdog ${watchdogState}`}
          detail={health.watchdog?.causes?.join(', ')}
        />
      )}

      {/* Quota disque critique */}
      {diskCritical && (
        <div
          role="alert"
          data-testid="disk-quota-critical"
          className="flex items-start gap-2 rounded-md border border-orange-700/60 bg-orange-950/40 px-4 py-2 text-sm text-orange-300"
        >
          <AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
          <span>{t('overview.disk_quota_critical', { pct: diskPct })}</span>
        </div>
      )}

      {/* Quota disque avertissement */}
      {diskWarning && !diskCritical && (
        <div
          role="status"
          data-testid="disk-quota-warning"
          className="flex items-start gap-2 rounded-md border border-yellow-700/60 bg-yellow-950/40 px-4 py-2 text-sm text-yellow-300"
        >
          <AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
          <span>{t('overview.disk_quota_warning', { pct: diskPct })}</span>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {/* Isolation */}
        <section aria-label={t('security.isolation_status')}>
          <IsolationStatus state={isolationState} />
          {isolationState === 'pass' && (
            <p
              className="mt-1 text-xs text-[var(--color-text-secondary)]"
              data-testid="isolation-no-cert"
            >
              {t('security.isolation_not_certified')}
            </p>
          )}
        </section>

        {/* Adaptateur actif */}
        <section
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-3"
          aria-label={t('overview.active_adapter')}
        >
          <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-secondary)]">
            {t('overview.active_adapter')}
          </p>
          {adapters && adapters.items.length > 0 ? (
            <p className="mt-1 text-sm font-semibold text-[var(--color-text-primary)]">
              {adapters.items[0].name}
              {adapters.items[0].version && (
                <span className="ml-1 font-normal text-[var(--color-text-secondary)]">
                  v{adapters.items[0].version}
                </span>
              )}
            </p>
          ) : (
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">{t('common.unknown')}</p>
          )}
        </section>
      </div>

      {/* Campagnes récentes */}
      <section aria-label={t('overview.recent_campaigns')}>
        <h2 className="mb-3 text-sm font-semibold text-[var(--color-text-primary)]">
          {t('overview.recent_campaigns')}
        </h2>

        {!campaigns || campaigns.items.length === 0 ? (
          <p
            role="status"
            data-testid="empty-state-campaigns"
            className="text-sm text-[var(--color-text-secondary)]"
          >
            {t('overview.no_campaigns')}
          </p>
        ) : (
          <ul className="space-y-2">
            {campaigns.items.slice(0, 5).map((campaign) => {
              const lastRun = campaign.runs?.[campaign.runs.length - 1]
              return (
                <li
                  key={campaign.id}
                  className="flex items-center justify-between rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-2 text-sm"
                >
                  <span className="font-medium text-[var(--color-text-primary)]">
                    {campaign.name}
                  </span>
                  <div className="flex items-center gap-4 text-xs text-[var(--color-text-secondary)]">
                    {lastRun && (
                      <>
                        <span data-testid={`run-status-${campaign.id}`}>{lastRun.status}</span>
                        {lastRun.metrics?.recall_det != null ? (
                          <span>Recall: {(lastRun.metrics.recall_det * 100).toFixed(0)} %</span>
                        ) : lastRun.metrics?.na_reason ? (
                          <span>N/A: {lastRun.metrics.na_reason}</span>
                        ) : null}
                      </>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </section>

      {/* Liens rapides */}
      <nav aria-label="Liens rapides" className="flex flex-wrap gap-3">
        {[
          { to: '/investigation/studio', label: t('overview.links_investigation'), icon: Search },
          { to: '/benchmark', label: t('overview.links_benchmark'), icon: BarChart2 },
          { to: '/learning', label: t('overview.links_learning'), icon: BookOpen },
          { to: '/reports', label: t('overview.links_reports'), icon: FileText },
        ].map(({ to, label, icon: Icon }) => (
          <Link
            key={to}
            to={to}
            className="flex items-center gap-2 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-3 py-2 text-xs font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
          >
            <Icon size={14} aria-hidden="true" />
            {label}
          </Link>
        ))}
      </nav>

      {/* État watchdog inline (récapitulatif) */}
      <WatchdogStatus
        state={watchdogState}
        causes={health.watchdog?.causes}
        lastHeartbeat={health.watchdog?.last_heartbeat}
      />
    </main>
  )
}
