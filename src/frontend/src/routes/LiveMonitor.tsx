// src/frontend/src/routes/LiveMonitor.tsx — Surveillance en direct (T-07-D)
// UC couverts : UC-CAMP-004, UC-CAMP-005, UC-CAMP-006
//
// Polling adaptatif (A-07-3) via usePolling :
//   - 2 s si RUNNING, 10 s sinon
//   - Page Visibility API : suspend quand onglet masqué
//   - AbortController : 0 requête concurrente
//   - Backoff exponentiel borné (2→4→8→30 s), réinitialisation à la réussite
//   - Reconnexion navigateur : reprend sans relancer la campagne
// INTERRUPTED (Watchdog) ≠ CANCELLED (utilisateur) : badges distincts
// data_completeness affiché en temps réel
// Résultats partiels consultables sur CANCELLED ou INTERRUPTED

import { useCallback, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { usePolling } from '@/hooks/usePolling'
import { IS_SIMULATED } from '@/lib/dataProvider'
import { simulatedCampaigns } from '@/fixtures/index'

// ── Types ──────────────────────────────────────────────────────────────────────

type RunStatus =
  | 'PENDING'
  | 'ADAPTER_READY'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'INTERRUPTED'
  | 'CANCELLED'

interface RunDetails {
  id: string
  campaign_id: string
  adapter: string
  status: RunStatus
  data_completeness: string | null
  metrics?: {
    recall_det: number | null
    fpr_det: number | null
    na_reason: string | null
  }
  error?: string
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function LiveMonitor() {
  const { t } = useTranslation(['ui', 'domains'])
  const [searchParams] = useSearchParams()
  const campaignId = searchParams.get('campaign')
  const runId = searchParams.get('run')

  // Priorité : runId direct, sinon déduit depuis campaign
  const targetId = runId ?? campaignId

  const [runData, setRunData] = useState<RunDetails | null>(null)
  const [cancelError, setCancelError] = useState<string | null>(null)
  const [cancelling, setCancelling] = useState(false)

  // En mode simulated, on injecte des données statiques et on désactive le polling
  const simulatedRun: RunDetails | null = IS_SIMULATED && targetId
    ? (() => {
        const camp = simulatedCampaigns.items.find(
          (c) => c.id === targetId || c.runs.some((r) => r.id === targetId),
        )
        if (!camp) return null
        const run = camp.runs.find((r) => r.id === targetId) ?? camp.runs[0]
        return {
          id: run.id,
          campaign_id: camp.id,
          adapter: run.adapter,
          status: run.status as RunStatus,
          data_completeness: run.data_completeness ?? null,
          metrics: run.metrics
            ? { recall_det: run.metrics.recall_det, fpr_det: run.metrics.fpr_det, na_reason: run.metrics.na_reason }
            : undefined,
        }
      })()
    : null

  const effectiveRun = IS_SIMULATED ? simulatedRun : runData
  const isRunning = effectiveRun?.status === 'RUNNING'

  const pollUrl = targetId
    ? (runId ? `/api/runs/${runId}` : `/api/campaigns/${campaignId}/runs/active`)
    : ''

  const handleData = useCallback((data: RunDetails) => {
    setRunData(data)
  }, [])

  const handleError = useCallback((_err: Error) => {
    // Backoff géré dans usePolling, on ne fait rien ici
  }, [])

  const { pollingStatus, backoffDelay, lastRefresh } = usePolling<RunDetails>({
    url: pollUrl,
    isRunning,
    enabled: !IS_SIMULATED && !!targetId,
    onData: handleData,
    onError: handleError,
  })

  async function handleCancel() {
    if (!effectiveRun) return
    if (IS_SIMULATED) return

    setCancelling(true)
    setCancelError(null)

    try {
      const res = await fetch(`/api/campaigns/${effectiveRun.campaign_id}/cancel`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ run_id: effectiveRun.id }),
      })
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
      // Le prochain cycle de polling va mettre à jour le statut
    } catch (err) {
      setCancelError(err instanceof Error ? err.message : t('errors:unknown', { ns: 'errors' }))
    } finally {
      setCancelling(false)
    }
  }

  // ── Rendu : aucun run ciblé ──────────────────────────────────────────────────

  if (!targetId) {
    return (
      <main className="flex-1 p-6 space-y-4">
        <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
          {t('live_monitor.title', { ns: 'ui' })}
        </h1>
        <div
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-4 space-y-2"
          data-testid="no-run-selected"
        >
          <p className="text-sm text-[var(--color-text-secondary)]">
            {t('live_monitor.empty_desc', {
              ns: 'ui',
              defaultValue:
                "Cette vue affiche l'avancement d'un run en cours : statut, complétude et métriques partielles. Aucun run actif pour le moment.",
            })}
          </p>
          <p className="text-xs text-[var(--color-text-secondary)]">
            {t('live_monitor.empty_action', {
              ns: 'ui',
              defaultValue: "Lancez une campagne depuis Campagnes pour voir les données ici.",
            })}
          </p>
        </div>
      </main>
    )
  }

  // ── Rendu principal ──────────────────────────────────────────────────────────

  return (
    <main className="flex-1 p-6 space-y-6">
      <div className="flex items-start justify-between">
        <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
          {t('live_monitor.title', { ns: 'ui' })}
        </h1>

        {/* Indicateur fraîcheur */}
        {!IS_SIMULATED && (
          <PollingIndicator
            pollingStatus={pollingStatus}
            backoffDelay={backoffDelay}
            lastRefresh={lastRefresh}
          />
        )}
      </div>

      {/* ── État du run ───────────────────────────────────────────────────── */}
      {effectiveRun ? (
        <section
          aria-label={t('nav.live_monitor', { ns: 'ui' })}
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-3 space-y-3"
          data-testid="run-status-section"
        >
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs text-[var(--color-text-secondary)]">
              {effectiveRun.id}
            </span>
            <RunStatusBadge status={effectiveRun.status} />
          </div>

          {/* data_completeness en temps réel */}
          {effectiveRun.data_completeness && (
            <p
              className="text-xs text-[var(--color-text-secondary)]"
              data-testid="data-completeness-live"
            >
              {t('campaigns.data_completeness', { ns: 'ui', value: effectiveRun.data_completeness })}
            </p>
          )}

          {/* Métriques partielles ou finales */}
          {effectiveRun.metrics && (
            <MetricsSummary metrics={effectiveRun.metrics} />
          )}

          {/* Message résultats partiels pour CANCELLED / INTERRUPTED */}
          {(effectiveRun.status === 'CANCELLED' || effectiveRun.status === 'INTERRUPTED') && (
            <p
              className="text-xs text-[var(--color-text-secondary)]"
              data-testid="partial-results-notice"
            >
              {t('campaigns.partial_results', { ns: 'ui' })}
            </p>
          )}

          {/* Erreur run */}
          {effectiveRun.error && (
            <p className="text-xs text-[var(--color-sev-critical)]" data-testid="run-error">
              {effectiveRun.error}
            </p>
          )}

          {/* Bouton annulation — seulement si run actif et pas simulated */}
          {!IS_SIMULATED && (effectiveRun.status === 'RUNNING' || effectiveRun.status === 'PENDING' || effectiveRun.status === 'ADAPTER_READY') && (
            <div>
              <button
                className="rounded-md border border-red-700/60 px-3 py-1.5 text-xs text-red-400 hover:bg-red-950/40 disabled:opacity-50"
                onClick={handleCancel}
                disabled={cancelling}
                data-testid="cancel-run-button"
              >
                {t('campaigns.cancel_run', { ns: 'ui' })}
              </button>
              {cancelError && (
                <p role="alert" className="mt-1 text-xs text-[var(--color-sev-critical)]" data-testid="cancel-error">
                  {cancelError}
                </p>
              )}
            </div>
          )}
        </section>
      ) : (
        !IS_SIMULATED && pollingStatus !== 'stopped' && (
          <div className="h-20 animate-pulse rounded-md bg-[var(--color-bg-elevated)]" data-testid="run-loading" />
        )
      )}
    </main>
  )
}

// ── PollingIndicator ──────────────────────────────────────────────────────────

function PollingIndicator({
  pollingStatus,
  backoffDelay,
  lastRefresh,
}: {
  pollingStatus: string
  backoffDelay: number
  lastRefresh: Date | null
}) {
  const { t } = useTranslation('ui')

  const label = pollingStatus === 'paused'
    ? t('live_monitor.polling_paused')
    : pollingStatus === 'backoff'
    ? t('live_monitor.polling_backoff')
    : t('live_monitor.polling_active')

  return (
    <div className="flex flex-col items-end gap-0.5" data-testid="polling-indicator">
      <span
        className={`text-xs ${pollingStatus === 'backoff' ? 'text-yellow-400' : pollingStatus === 'paused' ? 'text-[var(--color-text-secondary)]' : 'text-green-400'}`}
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

// ── RunStatusBadge ─────────────────────────────────────────────────────────────

function RunStatusBadge({ status }: { status: RunStatus }) {
  const { t } = useTranslation('domains')

  const config: Record<RunStatus, { key: string; cls: string; testId: string }> = {
    PENDING: { key: 'waf.run_pending', cls: 'border-gray-700/60 text-gray-400', testId: 'badge-pending' },
    ADAPTER_READY: { key: 'waf.run_adapter_ready', cls: 'border-yellow-700/60 text-yellow-400', testId: 'badge-adapter-ready' },
    RUNNING: { key: 'waf.run_running', cls: 'border-blue-700/60 text-blue-400', testId: 'badge-running' },
    COMPLETED: { key: 'waf.run_completed', cls: 'border-green-700/60 text-green-400', testId: 'badge-completed' },
    FAILED: { key: 'waf.run_failed', cls: 'border-red-700/60 text-red-400', testId: 'badge-failed' },
    INTERRUPTED: { key: 'waf.run_interrupted', cls: 'border-orange-700/60 text-orange-400', testId: 'badge-interrupted' },
    CANCELLED: { key: 'waf.run_cancelled', cls: 'border-gray-700/60 text-gray-500', testId: 'badge-cancelled' },
  }

  const cfg = config[status]

  return (
    <span
      className={`rounded-full border px-2 py-0.5 text-xs ${cfg.cls}`}
      data-testid={cfg.testId}
    >
      {t(cfg.key)}
    </span>
  )
}

// ── MetricsSummary ─────────────────────────────────────────────────────────────

function MetricsSummary({
  metrics,
}: {
  metrics: { recall_det: number | null; fpr_det: number | null; na_reason: string | null }
}) {
  const { t } = useTranslation('domains')

  return (
    <div className="flex flex-wrap gap-4 text-xs" data-testid="metrics-summary">
      <span>
        <span className="text-[var(--color-text-secondary)]">{t('metrics.recall_det')}: </span>
        <span className="text-[var(--color-text-primary)]">
          {metrics.recall_det !== null ? (metrics.recall_det * 100).toFixed(1) + ' %' : t('metrics.na_reason')}
        </span>
      </span>
      <span>
        <span className="text-[var(--color-text-secondary)]">{t('metrics.fpr_det')}: </span>
        <span className="text-[var(--color-text-primary)]">
          {metrics.fpr_det !== null ? (metrics.fpr_det * 100).toFixed(1) + ' %' : t('metrics.na_reason')}
        </span>
      </span>
      {metrics.na_reason && (
        <span className="text-[var(--color-text-secondary)]">
          ({t('metrics.na_reason')}: {metrics.na_reason})
        </span>
      )}
    </div>
  )
}
