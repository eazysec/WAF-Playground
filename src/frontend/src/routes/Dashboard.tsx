// src/frontend/src/routes/Dashboard.tsx — Overview (T-07-B)
// Données : GET /api/health, GET /api/resets/status, GET /api/campaigns, GET /api/adapters
// HEALTHY n'est pas présenté comme preuve d'isolation (spec T-07-B).

import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Search, BarChart2, BookOpen, FileText, AlertTriangle } from 'lucide-react'
import { useData } from '@/hooks/useData'
import { usePolling } from '@/hooks/usePolling'
import { IS_SIMULATED } from '@/lib/dataProvider'
import { IsolationStatus } from '@/components/app/IsolationStatus'
import { WatchdogStatus, computeWatchdogState } from '@/components/app/WatchdogStatus'
import { BlockingBanner } from '@/components/app/BlockingBanner'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'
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
  if (status === 'HEALTHY' || status === 'DEGRADED') return 'pass'
  if (status === 'FAILED') return 'fail'
  return 'indeterminate'
}

// ── Composant principal ───────────────────────────────────────────────────────

export default function Dashboard() {
  const { t } = useTranslation('ui')

  // Health : polling toutes les 60 s pour garder le heartbeat watchdog à jour.
  const [health, setHealth] = useState<HealthResponse | null>(
    IS_SIMULATED ? (simulatedHealth as unknown as HealthResponse) : null,
  )
  const [healthError, setHealthError] = useState<string | null>(null)
  const onHealthData = useCallback((data: HealthResponse) => {
    setHealth(data)
    setHealthError(null)
  }, [])
  const { lastRefresh } = usePolling<HealthResponse>({
    url: '/api/health',
    isRunning: false,
    enabled: !IS_SIMULATED,
    onData: onHealthData,
    onError: (err) => setHealthError(err.message),
  })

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
    health === null ||
    adaptersState.status === 'loading' ||
    campaignsState.status === 'loading'
  ) {
    return (
      <main className="flex-1 flex flex-col min-h-0" aria-busy="true" aria-label={t('common.loading')}>
        <div className="p-6 space-y-4 animate-pulse">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="h-16 rounded-lg bg-[var(--color-bg-elevated)]" />
          ))}
        </div>
      </main>
    )
  }

  // ── Erreur backend ───────────────────────────────────────────────────────────
  if (healthError) {
    return (
      <main className="flex-1 flex flex-col min-h-0">
        <div className="p-6">
          <div
            role="alert"
            className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
          >
            <p className="font-semibold">{t('common.error')}</p>
            <p className="mt-1 text-[var(--color-text-secondary)]">{healthError}</p>
          </div>
        </div>
      </main>
    )
  }

  const adapters = adaptersState.status === 'ok' ? adaptersState.data : null
  const campaigns = campaignsState.status === 'ok' ? campaignsState.data : null
  const resets = resetsState.status === 'ok' ? resetsState.data : null

  const isolationState = mapIsolationState(health.isolation?.status)
  const isBlocking = isolationState !== 'pass'

  // Le backend est la source de vérité : computeWatchdogState se limite à typer le statut.
  const watchdogState = computeWatchdogState(health.watchdog?.status ?? 'UNKNOWN')

  const diskPct = resets?.disk_usage_pct ?? 0
  const diskWarning = diskPct >= DISK_WARN_PCT && diskPct < DISK_CRIT_PCT
  const diskCritical = diskPct >= DISK_CRIT_PCT

  const activeAdapter = adapters && adapters.items.length > 0 ? adapters.items[0] : null

  return (
    <main className="flex-1 flex flex-col min-h-0">
      <PageHeader
        title={t('overview.title')}
        subtitle={t('overview.page_subtitle', {
          defaultValue: 'État du lab, campagnes récentes et liens rapides.',
        })}
      />

      <div className="p-6 space-y-5">
        {/* ── Alertes bloquantes ─────────────────────────────────────────────── */}
        {isBlocking && (
          <BlockingBanner message={t('security.blocking_banner')} />
        )}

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

        {/* ── Tuiles état : isolation + watchdog + adaptateur ───────────────── */}
        <GridLayout cols="three">
          <section aria-label={t('security.isolation_status')} className="min-w-0">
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

          <Panel>
            <p className="text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)] mb-2">
              Watchdog
            </p>
            <WatchdogStatus
              state={watchdogState}
              causes={health.watchdog?.causes}
              lastHeartbeat={health.watchdog?.last_heartbeat}
            />
            {lastRefresh && (
              <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                Données reçues à {lastRefresh.toLocaleTimeString()}
              </p>
            )}
          </Panel>

          <Panel>
            <p className="text-xs font-semibold uppercase tracking-widest text-[var(--color-text-secondary)] mb-2">
              {t('overview.active_adapter')}
            </p>
            {activeAdapter ? (
              <p className="text-sm font-semibold text-[var(--color-text-primary)]">
                {activeAdapter.name}
                {activeAdapter.version && (
                  <span className="ml-1 font-normal text-[var(--color-text-secondary)]">
                    v{activeAdapter.version}
                  </span>
                )}
              </p>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">{t('common.unknown')}</p>
            )}
          </Panel>
        </GridLayout>

        {/* ── Contenu principal : campagnes + liens rapides ─────────────────── */}
        <GridLayout cols="asymLeft">
          {/* Campagnes récentes */}
          <Panel title={t('overview.recent_campaigns')}>
            <section aria-label={t('overview.recent_campaigns')}>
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
                        className="flex items-center justify-between rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-sm"
                      >
                        <span className="font-medium text-[var(--color-text-primary)] truncate min-w-0 mr-2">
                          {campaign.name}
                        </span>
                        <div className="flex items-center gap-3 text-xs text-[var(--color-text-secondary)] shrink-0">
                          {lastRun && (
                            <>
                              <span data-testid={`run-status-${campaign.id}`}>{lastRun.status}</span>
                              {lastRun.metrics?.recall_det != null ? (
                                <span>Recall: {(lastRun.metrics.recall_det * 100).toFixed(0)} %</span>
                              ) : lastRun.metrics?.na_reason ? (
                                <span>N/A: {lastRun.metrics.na_reason}</span>
                              ) : null}
                              {lastRun.status === 'COMPLETED' && (
                                <Link
                                  to={`/benchmark?run=${lastRun.id}`}
                                  className="font-medium text-[var(--color-accent)] hover:underline"
                                  data-testid={`dashboard-results-link-${campaign.id}`}
                                >
                                  Résultats →
                                </Link>
                              )}
                            </>
                          )}
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </section>
          </Panel>

          {/* Liens rapides */}
          <Panel title={t('overview.quick_links', { defaultValue: 'Liens rapides' })}>
            <nav aria-label={t('overview.quick_links', { defaultValue: 'Liens rapides' })} className="space-y-2">
              {[
                { to: '/investigation/studio', label: t('overview.links_investigation'), icon: Search },
                { to: '/benchmark', label: t('overview.links_benchmark'), icon: BarChart2 },
                { to: '/learning', label: t('overview.links_learning'), icon: BookOpen },
                { to: '/reports', label: t('overview.links_reports'), icon: FileText },
              ].map(({ to, label, icon: Icon }) => (
                <Link
                  key={to}
                  to={to}
                  className="flex items-center gap-2 rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 text-xs font-medium text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-border)] transition-colors"
                >
                  <Icon size={14} aria-hidden="true" />
                  {label}
                </Link>
              ))}
            </nav>
          </Panel>
        </GridLayout>
      </div>
    </main>
  )
}
