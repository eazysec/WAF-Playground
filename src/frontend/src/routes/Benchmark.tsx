// src/frontend/src/routes/Benchmark.tsx — Métriques et benchmark (T-07-F)
// UC couverts : UC-MET-001 à UC-MET-005
//
// Affiche les matrices détection/prévention, latences par type d'action,
// section unknowns, couverture, complétude et notes épistémiques.
// comparability=not_comparable → mise en garde, chiffres sans valeur comparative fiable.
// 403 ≠ blocage WAF prouvé. Absence événement WAF ≠ absence de détection.

import { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useData } from '@/hooks/useData'
import { IS_SIMULATED } from '@/lib/dataProvider'
import { resolveNaContext, resolvePartialWarning, type CoverageContext, type MatrixType } from '@/lib/metricsContext'
import { simulatedMetrics, simulatedExperiment, simulatedCompare, simulatedExperimentMetrics, simulatedReportsList, simulatedFreeCompare } from '@/fixtures/index'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'
import { RunSelector } from '@/components/benchmark/RunSelector'
import { LatencyBarChart } from '@/components/benchmark/LatencyBarChart'
import type { RunLatencyData } from '@/components/benchmark/LatencyBarChart'
import { LatencyDistributionChart } from '@/components/benchmark/LatencyDistributionChart'
import { LatencyScatterChart } from '@/components/benchmark/LatencyScatterChart'
import type { ScatterPoint } from '@/components/benchmark/LatencyScatterChart'

// ── Types ──────────────────────────────────────────────────────────────────────

interface RunSummary {
  id: string
  status: string
  adapterType: string
  executionPath: string | null
  targetMode: string | null
  experimentId: string | null
  experimentOrder: number
}

interface ExperimentData {
  id: string
  name: string
  runs: RunSummary[]
}

interface CompareResult {
  comparability: { status: string; reasons: string[] }
  study_variable_differences?: Record<string, { a: string | null; b: string | null }>
  metrics_a: {
    detection: { recall: MetricValue; fpr: MetricValue }
    prevention: { recall: MetricValue; fpr: MetricValue }
  }
  metrics_b: {
    detection: { recall: MetricValue; fpr: MetricValue }
    prevention: { recall: MetricValue; fpr: MetricValue }
  }
}

interface OverheadData {
  value: number | null
  sample_size: number
  method: string
  na_reason: string | null
}

interface ExperimentComparison {
  paths: [string, string]
  run_ids: [string, string]
  comparability: string
  comparabilityReasons?: string[]
  relative_overhead?: OverheadData
}

interface ExperimentMetricsData {
  experiment_id: string
  comparisons: ExperimentComparison[]
}

interface MetricValue {
  value: number | null
  numerator: number
  denominator: number
  na_reason: string | null
}

interface LatencyGroup {
  p50: number | null
  p95: number | null
  p99: number | null
  sample_size: number
  low_sample: boolean
  percentile_method: string
}

interface RunnerInferred {
  total: number
  by_decision: Record<string, number>
  by_classification: Record<string, Record<string, number>>
  provenance: string
  note: string
}

interface MetricsData {
  run_id: string
  detection: { recall: MetricValue; fpr: MetricValue }
  prevention: { recall: MetricValue; fpr: MetricValue }
  latencies: { blocked: LatencyGroup; passing: LatencyGroup; error: LatencyGroup }
  unknowns: { count: number; reasons: string[] }
  coverage: {
    covered: number
    total: number
    by_matrix?: { detection: { evaluated: number }; prevention: { evaluated: number } }
  }
  unattributed_events?: Record<string, number>
  data_completeness: string
  comparability?: { status: string; reasons: string[] }
  runner_inferred?: RunnerInferred
  execution_path?: string | null
}

// ── Normalisation réponse backend ─────────────────────────────────────────────
//
// L'API retourne un schéma différent de MetricsData :
//   • detection/prevention se trouvent sous `metrics.detection` / `metrics.prevention`
//   • Latences : clés plates `latency_p50_ms_blocked.value` sous `metrics.performance`
//   • API utilise `passed` (bucket), pas `passing`
//   • coverage : `evaluated`/`eligible` au lieu de `covered`/`total`
//   • `data_completeness` est dans `coverage.data_completeness`, pas à la racine

function normalizeMetrics(raw: unknown): MetricsData {
  const r = raw as Record<string, unknown>
  const metrics = (r.metrics ?? {}) as Record<string, unknown>
  const detection = (metrics.detection ?? {}) as Record<string, unknown>
  const prevention = (metrics.prevention ?? {}) as Record<string, unknown>
  const performance = (metrics.performance ?? {}) as Record<string, unknown>
  const coverage = (r.coverage ?? {}) as Record<string, unknown>
  const unknowns = (r.unknowns ?? { count: 0, reasons: [] }) as Record<string, unknown>

  function latencyGroup(bucket: string): LatencyGroup {
    const p50 = (performance[`latency_p50_ms_${bucket}`] ?? {}) as Record<string, unknown>
    const p95 = (performance[`latency_p95_ms_${bucket}`] ?? {}) as Record<string, unknown>
    const p99 = (performance[`latency_p99_ms_${bucket}`] ?? {}) as Record<string, unknown>
    return {
      p50: (p50.value as number | null) ?? null,
      p95: (p95.value as number | null) ?? null,
      p99: (p99.value as number | null) ?? null,
      sample_size: (p50.sample_size as number) ?? 0,
      low_sample: (p50.low_sample as boolean) ?? false,
      percentile_method: (p50.percentile_method as string) ?? 'linear',
    }
  }

  return {
    run_id: (r.run_id as string) ?? '',
    detection: {
      recall: detection.recall as MetricValue,
      fpr: detection.fpr as MetricValue,
    },
    prevention: {
      recall: prevention.recall as MetricValue,
      fpr: prevention.fpr as MetricValue,
    },
    latencies: {
      blocked: latencyGroup('blocked'),
      passing: latencyGroup('passed'),  // API bucket = "passed"
      error: latencyGroup('error'),
    },
    unknowns: {
      count: (unknowns.count as number) ?? 0,
      reasons: (unknowns.reasons as string[]) ?? [],
    },
    coverage: {
      covered: (coverage.evaluated as number) ?? 0,
      total: (coverage.eligible as number) ?? 0,
      by_matrix: (coverage.by_matrix as MetricsData['coverage']['by_matrix']) ?? undefined,
    },
    unattributed_events: (r.unattributed_events as Record<string, number>) ?? undefined,
    data_completeness: (coverage.data_completeness as string) ?? 'unknown',
    comparability: r.comparability as MetricsData['comparability'],
    runner_inferred: r.runner_inferred as RunnerInferred | undefined,
    execution_path: (r.execution_path as string | null) ?? null,
  }
}

// ── Normalisation réponse compare (D-46) ──────────────────────────────────────
//
// L'API retourne du camelCase avec metrics.detection.ratios.recallDet.{a, b}
// On normalise vers CompareResult (même forme que le fixture simulatedCompare).

function normalizeCompare(raw: unknown): CompareResult {
  const r = raw as Record<string, unknown>
  const metrics = (r.metrics ?? {}) as Record<string, unknown>
  const det = (metrics.detection ?? {}) as Record<string, unknown>
  const detRatios = (det.ratios ?? {}) as Record<string, unknown>
  const prev = (metrics.prevention ?? {}) as Record<string, unknown>
  const prevRatios = (prev.ratios ?? {}) as Record<string, unknown>

  function side(ratioObj: unknown, side: 'a' | 'b', naKey: 'naReasonA' | 'naReasonB'): MetricValue {
    const p = (ratioObj ?? {}) as Record<string, unknown>
    return {
      value: (p[side] as number | null) ?? null,
      numerator: 0,
      denominator: 0,
      na_reason: (p[naKey] as string | null) ?? null,
    }
  }

  return {
    comparability: {
      status: (r.comparability as string) ?? 'not_comparable',
      reasons: (r.comparabilityReasons as string[]) ?? [],
    },
    study_variable_differences: (r.studyVariableDifferences as CompareResult['study_variable_differences']) ?? undefined,
    metrics_a: {
      detection: {
        recall: side(detRatios.recallDet, 'a', 'naReasonA'),
        fpr: side(detRatios.fprDet, 'a', 'naReasonA'),
      },
      prevention: {
        recall: side(prevRatios.recallPrev, 'a', 'naReasonA'),
        fpr: side(prevRatios.fprPrev, 'a', 'naReasonA'),
      },
    },
    metrics_b: {
      detection: {
        recall: side(detRatios.recallDet, 'b', 'naReasonB'),
        fpr: side(detRatios.fprDet, 'b', 'naReasonB'),
      },
      prevention: {
        recall: side(prevRatios.recallPrev, 'b', 'naReasonB'),
        fpr: side(prevRatios.fprPrev, 'b', 'naReasonB'),
      },
    },
  }
}

// ── Helper adaptateur ─────────────────────────────────────────────────────────

const WAF_LABELS: Record<string, string> = {
  'modsecurity-crs': 'ModSecurity CRS',
  'coraza-crs': 'Coraza CRS',
  'no-waf': 'Sans WAF',
  'generic-http': 'HTTP générique',
  'none': 'Baseline directe',
}

function wafLabel(adapterType: string | null | undefined): string {
  if (!adapterType) return '—'
  return WAF_LABELS[adapterType] ?? adapterType
}

// ── Composant principal ────────────────────────────────────────────────────────

// ── Types F86 ──────────────────────────────────────────────────────────────────

interface ReportListItem {
  runId: string
  campaignName: string | null
  experimentId: string | null
  executionPath: string | null
  adapterType: string
  completedAt: string | null
  dataCompleteness: string
  snapshotSummary: { paranoiaLevel: number | null; crsVersion: string | null; wafMode: string | null } | null
}

interface FreeCompareRun {
  id: string
  executionPath: string | null
  campaignId: string | null
  campaignName: string | null
}

interface FreeCompareLatency {
  a: number | null
  b: number | null
  naReasonA: string | null
  naReasonB: string | null
}

interface FreeCompareConfigDiff {
  paranoia_level?: { a: number | null; b: number | null }
  exclusionsAdded?: string[]
  exclusionsRemoved?: string[]
}

interface FreeCompareData {
  runA: FreeCompareRun
  runB: FreeCompareRun
  configDiff?: FreeCompareConfigDiff
  comparability: string
  comparabilityReasons: string[]
  studyVariableDifferences?: Record<string, { a: string | null; b: string | null }>
  metrics: {
    detection: { ratios: { recallDet: { a: number | null; b: number | null; naReasonA: string | null; naReasonB: string | null }; fprDet: { a: number | null; b: number | null; naReasonA: string | null; naReasonB: string | null } } }
    prevention: { ratios: { recallPrev: { a: number | null; b: number | null; naReasonA: string | null; naReasonB: string | null }; fprPrev: { a: number | null; b: number | null; naReasonA: string | null; naReasonB: string | null } } }
    latency: {
      blockedP50Ms: FreeCompareLatency
      blockedP95Ms: FreeCompareLatency
      blockedP99Ms: FreeCompareLatency
      passedP50Ms: FreeCompareLatency
      passedP95Ms: FreeCompareLatency
      passedP99Ms: FreeCompareLatency
    }
  }
  dataCompleteness: { runA: string; runB: string }
}

export default function Benchmark() {
  const { t } = useTranslation(['ui', 'domains'])
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const runId = searchParams.get('run')
  const experimentId = searchParams.get('experiment')
  const runA = searchParams.get('run_a')
  const runB = searchParams.get('run_b')
  const runsParam = searchParams.get('runs')
  const multiRunIds = runsParam ? runsParam.split(',').filter(Boolean).slice(0, 8) : []
  const isMultiRuns = multiRunIds.length >= 2

  const isFreeCompare = !!(runA && runB)
  const isEmpty = !runId && !experimentId && !isFreeCompare && !isMultiRuns

  // Mode run unique
  const metricsState = useData<unknown>(
    `/api/runs/${runId ?? '_'}/metrics`,
    simulatedMetrics,
    { skip: !runId || !!experimentId || isFreeCompare },
  )

  // Mode expérience comparative
  const experimentState = useData<unknown>(
    `/api/experiments/${experimentId ?? '_'}`,
    simulatedExperiment,
    { skip: !experimentId },
  )

  // Mode comparaison libre (F86)
  const freeCompareState = useData<unknown>(
    `/api/runs/${runA ?? '_'}/compare/${runB ?? '_'}`,
    simulatedFreeCompare,
    { skip: !isFreeCompare },
  )

  // Récents (état vide)
  const recentState = useData<unknown>(
    '/api/reports?limit=5',
    simulatedReportsList,
    { skip: !isEmpty },
  )

  const handleSelectRun = (id: string) => navigate(`/benchmark?run=${id}`)
  const handleSelectFreeCompare = (a: string, b: string) => navigate(`/benchmark?run_a=${a}&run_b=${b}`)
  const handleSelectExperiment = (id: string) => navigate(`/benchmark?experiment=${id}`)
  const handleSelectMultiRuns = (ids: string[]) =>
    navigate(`/benchmark?runs=${ids.slice(0, 8).join(',')}`)

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      {IS_SIMULATED && (
        <div
          data-testid="benchmark-demo-banner"
          className="bg-yellow-950/60 border-b border-yellow-700/40 px-6 py-2 text-xs text-yellow-400 text-center"
        >
          {t('benchmark.demo_banner', { ns: 'ui' })}
        </div>
      )}

      <PageHeader
        title={t('metrics.title', { ns: 'ui' })}
        subtitle={
          experimentId
            ? t('metrics.experiment_subtitle', { ns: 'ui', defaultValue: 'Comparaison des runs de l\'expérience sélectionnée.' })
            : isFreeCompare
            ? t('benchmark.free_compare_title', { ns: 'ui' })
            : t('metrics.page_subtitle', { ns: 'ui', defaultValue: 'Matrices de détection/prévention et latences pour le run sélectionné.' })
        }
      />

      <div className="p-6 space-y-5 max-w-5xl">
        {/* ── Bouton sélecteur permanent ── */}
        <div className="flex items-center gap-3">
          <RunSelector
            currentRunId={runId ?? runA ?? undefined}
            onSelectRun={handleSelectRun}
            onSelectFreeCompare={handleSelectFreeCompare}
            onSelectExperiment={handleSelectExperiment}
            onSelectMultiRuns={handleSelectMultiRuns}
          />
          {/* Breadcrumb retour campagne */}
          {(runId || isFreeCompare) && (
            <button
              data-testid="benchmark-breadcrumb-campaigns"
              onClick={() => navigate('/campaigns')}
              className="text-xs text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] underline underline-offset-2"
            >
              {t('benchmark.back_to_campaigns', { ns: 'ui' })}
            </button>
          )}
        </div>

        {/* ── Mode expérience ── */}
        {experimentId && experimentState.status === 'loading' && (
          <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" data-testid="experiment-loading" />
        )}
        {experimentId && experimentState.status === 'error' && (
          <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]" data-testid="experiment-error">
            {(experimentState as { status: 'error'; message: string }).message}
          </div>
        )}
        {experimentId && experimentState.status === 'ok' && (
          <ExperimentBenchmark experiment={experimentState.data as ExperimentData} />
        )}

        {/* ── Mode comparaison libre (F86) ── */}
        {isFreeCompare && freeCompareState.status === 'loading' && (
          <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" data-testid="free-compare-loading" />
        )}
        {isFreeCompare && freeCompareState.status === 'error' && (
          <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]" data-testid="free-compare-error">
            {(freeCompareState as { status: 'error'; message: string }).message}
          </div>
        )}
        {isFreeCompare && freeCompareState.status === 'ok' && (
          <FreeCompareContent
            data={freeCompareState.data as FreeCompareData}
          />
        )}

        {/* ── Mode run unique ── */}
        {!experimentId && !isFreeCompare && runId && metricsState.status === 'loading' && (
          <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" data-testid="metrics-loading" />
        )}
        {!experimentId && !isFreeCompare && runId && metricsState.status === 'error' && (
          <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]" data-testid="metrics-error">
            {(metricsState as { status: 'error'; message: string }).message}
          </div>
        )}
        {!experimentId && !isFreeCompare && runId && metricsState.status === 'ok' && (
          <BenchmarkContent
            metrics={IS_SIMULATED ? (metricsState.data as MetricsData) : normalizeMetrics(metricsState.data)}
            runId={runId ?? undefined}
          />
        )}

        {/* ── Mode multi-runs (F90) ── */}
        {isMultiRuns && (
          <MultiRunsContent runIds={multiRunIds} />
        )}

        {/* ── État vide enrichi ── */}
        {isEmpty && (
          <BenchmarkEmpty recentState={recentState} />
        )}
      </div>
    </main>
  )
}

// ── État vide enrichi (F86) ───────────────────────────────────────────────────

function BenchmarkEmpty({ recentState }: { recentState: { status: string; data?: unknown } }) {
  const { t } = useTranslation(['ui'])

  const items = recentState.status === 'ok'
    ? ((recentState.data as { items?: ReportListItem[] })?.items ?? [])
    : []

  if (items.length === 0) {
    return (
      <div
        data-testid="benchmark-no-runs-message"
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-6 py-8 text-center"
      >
        <p className="text-xs text-[var(--color-text-secondary)]">
          {t('benchmark.no_runs_message', { ns: 'ui' })}
        </p>
      </div>
    )
  }

  return (
    <div data-testid="benchmark-recent-runs" className="space-y-2">
      <p className="text-xs font-medium text-[var(--color-text-secondary)]">
        {t('benchmark.recent_runs_title', { ns: 'ui' })}
      </p>
      {items.slice(0, 5).map((item) => (
        <div key={item.runId} className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-4 py-3 text-xs text-[var(--color-text-primary)]">
          <span className="font-medium">{item.campaignName ?? '—'}</span>
          {' · '}{wafLabel(item.adapterType)}{item.executionPath ? ` · ${item.executionPath}` : ''}
        </div>
      ))}
    </div>
  )
}

// ── Mode multi-runs (F90) ─────────────────────────────────────────────────────

interface MultiRunMetrics {
  runId: string
  adapterType: string
  label: string
  recallDetection: number | null
  p50PassingMs: number | null
  latencies: { blocked: LatencyGroup; passing: LatencyGroup; error: LatencyGroup }
}

function MultiRunsContent({ runIds }: { runIds: string[] }) {
  const [results, setResults] = useState<MultiRunMetrics[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    setError(null)
    Promise.all(
      runIds.map(async (id) => {
        const r = await fetch(`/api/runs/${id}/metrics`)
        if (!r.ok) throw new Error(`Run ${id} : erreur ${r.status}`)
        const raw = await r.json()
        const m = normalizeMetrics(raw)
        return {
          runId: id,
          adapterType: (raw as Record<string, unknown>).adapter_type as string ?? 'unknown',
          label: id.slice(0, 8),
          recallDetection: m.detection.recall?.value ?? null,
          p50PassingMs: m.latencies.passing.p50,
          latencies: m.latencies,
        } satisfies MultiRunMetrics
      }),
    )
      .then(setResults)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false))
  }, [runIds.join(',')])  // eslint-disable-line react-hooks/exhaustive-deps

  if (loading) {
    return (
      <div
        className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
        data-testid="multirun-loading"
      />
    )
  }

  if (error) {
    return (
      <div
        role="alert"
        className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
        data-testid="multirun-error"
      >
        {error}
      </div>
    )
  }

  const scatterPoints: ScatterPoint[] = results.map((r) => ({
    runId: r.runId,
    label: r.label,
    adapterType: r.adapterType,
    recallDetection: r.recallDetection,
    p50PassingMs: r.p50PassingMs,
  }))

  const barRuns: RunLatencyData[] = results.map((r) => ({
    name: r.label,
    blocked: r.latencies.blocked,
    passing: r.latencies.passing,
    error: r.latencies.error,
  }))

  return (
    <div data-testid="multirun-view" className="space-y-5">
      <p className="text-xs font-medium text-[var(--color-text-primary)]">
        Analyse {results.length} runs
      </p>

      {/* Scatter recall × latence P50 */}
      <Panel title="Rappel détection × Latence P50 passante">
        <LatencyScatterChart points={scatterPoints} />
      </Panel>

      {/* Barres latences N séries */}
      <LatencyBarChart runs={barRuns} title="Latences comparées — tous les runs" />
    </div>
  )
}

// ── Contenu comparaison libre (F86) ───────────────────────────────────────────

function FreeCompareContent({ data }: { data: FreeCompareData }) {
  const { t } = useTranslation(['ui'])
  const hasOverhead = data.runA.executionPath === 'C' || data.runB.executionPath === 'C'
  const hasPartialA = data.dataCompleteness.runA === 'partial'
  const hasPartialB = data.dataCompleteness.runB === 'partial'

  // Réutilise normalizeCompare pour les métriques de détection/prévention
  const compareResult = normalizeCompare(data)

  // Label court pour les en-têtes de colonnes du tableau
  function runShortLabel(run: FreeCompareRun): string {
    if (run.executionPath) return `Chemin ${run.executionPath}`
    const campaign = run.campaignName && run.campaignName !== '__playground__' ? run.campaignName : null
    return campaign ? campaign.slice(0, 16) : run.id.slice(0, 8)
  }

  // Label complet pour les cartes d'identité des runs
  function runFullLabel(run: FreeCompareRun): string {
    const campaign = run.campaignName && run.campaignName !== '__playground__' ? run.campaignName : null
    const parts = [campaign, run.executionPath ? `Chemin ${run.executionPath}` : null].filter(Boolean)
    return parts.join(' · ') || run.id.slice(0, 8)
  }

  let labelA = runShortLabel(data.runA)
  let labelB = runShortLabel(data.runB)
  // Désambiguïser si les deux labels sont identiques
  if (labelA === labelB) {
    labelA = `${labelA} (1)`
    labelB = `${labelB} (2)`
  }

  return (
    <div data-testid="free-compare-view" className="space-y-5">
      {/* Identité des runs A et B */}
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 space-y-0.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-text-secondary)]">Run A</p>
          <p className="text-xs font-medium text-[var(--color-text-primary)] truncate">{runFullLabel(data.runA)}</p>
          {hasPartialA && (
            <p className="text-[10px] text-yellow-400" data-testid="free-compare-completeness-warning">Données partielles</p>
          )}
        </div>
        <div className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 space-y-0.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-text-secondary)]">Run B</p>
          <p className="text-xs font-medium text-[var(--color-text-primary)] truncate">{runFullLabel(data.runB)}</p>
          {hasPartialB && !hasPartialA && (
            <p className="text-[10px] text-yellow-400" data-testid="free-compare-completeness-warning">Données partielles</p>
          )}
          {hasPartialB && hasPartialA && (
            <p className="text-[10px] text-yellow-400">Données partielles</p>
          )}
        </div>
      </div>

      {/* Tableau comparaison détection/prévention — badge comparabilité géré par CompareTable */}
      <CompareTable
        compare={compareResult}
        labelA={labelA}
        labelB={labelB}
        overhead={null}
        overheadPath={null}
      />

      {/* Latences comparées (F86 — libellé distinct de "Surcoût WAF") */}
      <div data-testid="free-compare-latencies" className="space-y-2">
        <p className="text-sm font-medium text-[var(--color-text-primary)]">
          {t('benchmark.latency_comparison_title', { ns: 'ui' })}
        </p>
        <Panel title="Bloquées">
          <FreeCompareLatencyTable
            labelA={labelA}
            labelB={labelB}
            rows={[
              { label: 'P50', a: data.metrics.latency.blockedP50Ms.a, b: data.metrics.latency.blockedP50Ms.b },
              { label: 'P95', a: data.metrics.latency.blockedP95Ms.a, b: data.metrics.latency.blockedP95Ms.b },
              { label: 'P99', a: data.metrics.latency.blockedP99Ms.a, b: data.metrics.latency.blockedP99Ms.b },
            ]}
          />
        </Panel>
        <Panel title="Passantes">
          <FreeCompareLatencyTable
            labelA={labelA}
            labelB={labelB}
            rows={[
              { label: 'P50', a: data.metrics.latency.passedP50Ms.a, b: data.metrics.latency.passedP50Ms.b },
              { label: 'P95', a: data.metrics.latency.passedP95Ms.a, b: data.metrics.latency.passedP95Ms.b },
              { label: 'P99', a: data.metrics.latency.passedP99Ms.a, b: data.metrics.latency.passedP99Ms.b },
            ]}
          />
        </Panel>
      </div>

      {/* F88 — LatencyBarChart comparatif (2 séries run A / run B) */}
      {(() => {
        const runAData: RunLatencyData = {
          name: labelA,
          blocked: { p50: data.metrics.latency.blockedP50Ms.a, p95: data.metrics.latency.blockedP95Ms.a, p99: data.metrics.latency.blockedP99Ms.a, sample_size: 0, low_sample: false, percentile_method: 'linear' },
          passing: { p50: data.metrics.latency.passedP50Ms.a, p95: data.metrics.latency.passedP95Ms.a, p99: data.metrics.latency.passedP99Ms.a, sample_size: 0, low_sample: false, percentile_method: 'linear' },
          error: { p50: null, p95: null, p99: null, sample_size: 0, low_sample: false, percentile_method: 'linear' },
        }
        const runBData: RunLatencyData = {
          name: labelB,
          blocked: { p50: data.metrics.latency.blockedP50Ms.b, p95: data.metrics.latency.blockedP95Ms.b, p99: data.metrics.latency.blockedP99Ms.b, sample_size: 0, low_sample: false, percentile_method: 'linear' },
          passing: { p50: data.metrics.latency.passedP50Ms.b, p95: data.metrics.latency.passedP95Ms.b, p99: data.metrics.latency.passedP99Ms.b, sample_size: 0, low_sample: false, percentile_method: 'linear' },
          error: { p50: null, p95: null, p99: null, sample_size: 0, low_sample: false, percentile_method: 'linear' },
        }
        return (
          <LatencyBarChart
            runs={[runAData, runBData]}
            title="Latences comparées — vue graphique"
          />
        )
      })()}

      {/* F-RLB-04 — Configuration comparée (paranoia_level + exclusions) */}
      {(() => {
        const diff = data.configDiff
        const plA = diff?.paranoia_level?.a ?? null
        const plB = diff?.paranoia_level?.b ?? null
        const plChanged = plA !== null || plB !== null
        const excAdded = diff?.exclusionsAdded ?? []
        const excRemoved = diff?.exclusionsRemoved ?? []
        const hasDiff = plChanged || excAdded.length > 0 || excRemoved.length > 0
        return (
          <div data-testid="free-compare-config-diff" className="space-y-2">
            <p className="text-sm font-medium text-[var(--color-text-primary)]">
              {t('benchmark.config_diff_title', { ns: 'ui' })}
            </p>
            {!hasDiff && (
              <p className="text-xs text-[var(--color-text-secondary)]">{t('benchmark.config_diff_no_diff', { ns: 'ui' })}</p>
            )}
            {plChanged && (
              <div className="flex items-center gap-3 text-xs">
                <span className="text-[var(--color-text-secondary)]">{t('benchmark.config_diff_paranoia_level', { ns: 'ui' })}</span>
                <span data-testid="config-diff-paranoia-a" className="font-mono text-[var(--color-text-primary)]">A: {plA ?? '—'}</span>
                <span className="text-[var(--color-text-secondary)]">→</span>
                <span data-testid="config-diff-paranoia-b" className="font-mono text-[var(--color-text-primary)]">B: {plB ?? '—'}</span>
                {plA !== plB && <span className="text-yellow-400 text-[10px] font-semibold uppercase tracking-wide">diff</span>}
              </div>
            )}
            {excAdded.length > 0 && (
              <div className="space-y-1">
                <p className="text-xs text-[var(--color-text-secondary)]">{t('benchmark.config_diff_exclusions_added', { ns: 'ui' })}</p>
                <ul data-testid="config-diff-exclusions-added" className="space-y-0.5">
                  {excAdded.map((ex) => (
                    <li key={ex} className="font-mono text-[10px] text-[var(--color-text-primary)] bg-green-950/40 rounded px-2 py-0.5">{ex}</li>
                  ))}
                </ul>
              </div>
            )}
            {excRemoved.length > 0 && (
              <div className="space-y-1">
                <p className="text-xs text-[var(--color-text-secondary)]">{t('benchmark.config_diff_exclusions_removed', { ns: 'ui' })}</p>
                <ul data-testid="config-diff-exclusions-removed" className="space-y-0.5">
                  {excRemoved.map((ex) => (
                    <li key={ex} className="font-mono text-[10px] text-[var(--color-text-primary)] bg-red-950/40 rounded px-2 py-0.5">{ex}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )
      })()}

      {/* Note overhead WAF — uniquement si l'un des runs a execution_path=C */}
      {hasOverhead && (
        <div
          data-testid="free-compare-overhead-note"
          className="text-xs text-[var(--color-text-secondary)] border-l-2 border-[var(--color-border)] pl-3"
        >
          {t('benchmark.overhead_waf_note', { ns: 'ui' })}
        </div>
      )}
    </div>
  )
}

function FreeCompareLatencyTable({
  labelA,
  labelB,
  rows,
}: {
  labelA: string
  labelB: string
  rows: { label: string; a: number | null; b: number | null }[]
}) {
  return (
    <table className="min-w-full text-xs">
      <thead>
        <tr className="border-b border-[var(--color-border)]">
          <th className="pb-1.5 pr-4 text-left font-medium text-[var(--color-text-secondary)]">Percentile</th>
          <th className="pb-1.5 px-3 text-right font-medium text-[var(--color-text-primary)]">{labelA}</th>
          <th className="pb-1.5 pl-3 text-right font-medium text-[var(--color-text-primary)]">{labelB}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(({ label, a, b }) => (
          <tr key={label} className="border-b border-[var(--color-border)]/40 last:border-0">
            <td className="py-1 pr-4 text-[var(--color-text-secondary)]">{label}</td>
            <td className="py-1 px-3 text-right tabular-nums text-[var(--color-text-primary)]">
              {a != null ? `${parseFloat(a.toFixed(3))} ms` : '—'}
            </td>
            <td className="py-1 pl-3 text-right tabular-nums text-[var(--color-text-primary)]">
              {b != null ? `${parseFloat(b.toFixed(3))} ms` : '—'}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

// ── Contenu principal (état ok) ───────────────────────────────────────────────

function BenchmarkContent({ metrics, runId }: { metrics: MetricsData; runId?: string }) {
  const { t } = useTranslation(['ui', 'domains'])
  const isNotComparable = metrics.comparability?.status === 'not_comparable'
  const isPartial = metrics.data_completeness === 'partial'
  const allNative = [
    metrics.detection.recall,
    metrics.detection.fpr,
    metrics.prevention.recall,
    metrics.prevention.fpr,
  ]
  const noNativeTelemetry = allNative.every(m => m?.value === null || m?.value === undefined)

  const executionPath = metrics.execution_path ?? null
  const coverageCtx: CoverageContext = {
    eligible: metrics.coverage.total,
    evaluated: metrics.coverage.covered,
    unknowns_count: metrics.unknowns.count,
    by_matrix: metrics.coverage.by_matrix,
  }

  function naMsg(metric: MetricValue, matrixType: MatrixType): string | undefined {
    const resolved = resolveNaContext(metric, coverageCtx, executionPath, matrixType)
    if (!resolved) return undefined
    return t(resolved.key, { ns: 'domains', ...(resolved.params ?? {}) }) as string
  }

  const partialWarning = resolvePartialWarning(coverageCtx)
  const partialWarningMsg = partialWarning
    ? t(partialWarning.key, { ns: 'domains', ...partialWarning.params }) as string
    : null

  return (
    <>
      {/* Mise en garde comparabilité */}
      {isNotComparable && (
        <div
          role="alert"
          className="rounded-md border border-yellow-700/60 bg-yellow-950/40 px-4 py-3 text-sm text-yellow-400"
          data-testid="not-comparable-warning"
        >
          {t('metrics.not_comparable_warning', {
            ns: 'ui',
            reasons: metrics.comparability!.reasons.join(', '),
          })}
        </div>
      )}

      {/* Complétude */}
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-xs text-[var(--color-text-secondary)]" data-testid="data-completeness-value">
          {t('reports.completeness', {
            ns: 'ui',
            value: isPartial
              ? t('reports.completeness_partial', { ns: 'ui', defaultValue: 'Partielle' })
              : metrics.data_completeness === 'complete'
              ? t('reports.completeness_complete', { ns: 'ui', defaultValue: 'Complète' })
              : metrics.data_completeness,
          })}
        </span>
        {isPartial && (
          <span
            role="alert"
            className="text-xs text-yellow-400"
            data-testid="data-completeness-partial"
          >
            {t('metrics.low_sample_warning', { ns: 'ui', defaultValue: 'Données incomplètes — résultats à interpréter avec précaution.' })}
          </span>
        )}
      </div>

      {/* Matrices : détection + prévention côte à côte */}
      <GridLayout cols="two">
        <Panel title={t('metrics.detection_matrix', { ns: 'ui' })}>
          <div className="space-y-3" data-testid="detection-matrix">
            <MetricRow
              label={t('metrics.recall_det', { ns: 'domains' })}
              metric={metrics.detection.recall}
              testIdPrefix="recall-det"
              naMessage={naMsg(metrics.detection.recall, 'detection_recall')}
            />
            <MetricRow
              label={t('metrics.fpr_det', { ns: 'domains' })}
              metric={metrics.detection.fpr}
              testIdPrefix="fpr-det"
              naMessage={naMsg(metrics.detection.fpr, 'detection_fpr')}
            />
            {partialWarningMsg && (
              <p className="text-xs text-yellow-400/80" data-testid="detection-partial-warning">
                {partialWarningMsg}
              </p>
            )}
          </div>
        </Panel>

        <Panel title={t('metrics.prevention_matrix', { ns: 'ui' })}>
          <div className="space-y-3" data-testid="prevention-matrix">
            <MetricRow
              label={t('metrics.recall_prev', { ns: 'domains' })}
              metric={metrics.prevention.recall}
              testIdPrefix="recall-prev"
              naMessage={naMsg(metrics.prevention.recall, 'prevention_recall')}
            />
            <MetricRow
              label={t('metrics.fpr_prev', { ns: 'domains' })}
              metric={metrics.prevention.fpr}
              testIdPrefix="fpr-prev"
              naMessage={naMsg(metrics.prevention.fpr, 'prevention_fpr')}
            />
            {partialWarningMsg && (
              <p className="text-xs text-yellow-400/80" data-testid="prevention-partial-warning">
                {partialWarningMsg}
              </p>
            )}
          </div>
        </Panel>
      </GridLayout>

      {/* Latences — 3 colonnes avec scroll horizontal sur mobile */}
      <Panel title={t('metrics.latencies', { ns: 'ui' })}>
        <div className="overflow-x-auto" data-testid="latencies-section">
          <div className="grid grid-cols-3 gap-4 min-w-[480px]">
            <LatencyColumn
              label={t('metrics.latency_blocked', { ns: 'ui' })}
              data={metrics.latencies.blocked}
              testId="latency-blocked"
            />
            <LatencyColumn
              label={t('metrics.latency_passing', { ns: 'ui' })}
              data={metrics.latencies.passing}
              testId="latency-passing"
            />
            <LatencyColumn
              label={t('metrics.latency_error', { ns: 'ui' })}
              data={metrics.latencies.error}
              testId="latency-error"
            />
          </div>
        </div>
        {/* P5 — Note conditionnelle : latence bloquée < latence passante */}
        {metrics.latencies.blocked.p50 !== null &&
         metrics.latencies.passing.p50 !== null &&
         metrics.latencies.blocked.p50 < metrics.latencies.passing.p50 && (
          <p
            className="mt-3 text-xs text-[var(--color-text-secondary)]"
            data-testid="latency-blocked-lower-note"
          >
            {t('metrics.latency_blocked_lower_note', { ns: 'ui' })}
          </p>
        )}
      </Panel>

      {/* F88 — LatencyBarChart : complément visuel des tableaux LatencyColumn */}
      <LatencyBarChart
        runs={[{
          name: 'Ce run',
          blocked: metrics.latencies.blocked,
          passing: metrics.latencies.passing,
          error: metrics.latencies.error,
        }]}
        title="Latences — vue graphique"
      />

      {/* F89 — Distribution des latences passantes */}
      {runId && (
        <div data-testid="latency-dist-section">
          <p className="text-xs font-medium text-[var(--color-text-primary)] mb-2">
            Distribution des latences — Passantes
          </p>
          <LatencyDistributionChart runId={runId} bucket="passed" />
        </div>
      )}

      {/* Couverture d'évaluation + Inconnus */}
      <GridLayout cols="two">
        {/* P1 — Section renommée "Couverture d'évaluation" */}
        <Panel title={t('metrics.coverage_evaluation', { ns: 'ui' })}>
          <div data-testid="coverage-section">
            <p className="text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]">
              {metrics.coverage.covered}
              <span className="text-sm font-normal text-[var(--color-text-secondary)]"> / {metrics.coverage.total}</span>
            </p>
            <p className="text-xs text-[var(--color-text-secondary)] mt-1">
              {t('metrics.coverage_evaluation_subtitle', { ns: 'ui' })}
            </p>
            {/* P2 — by_matrix : affiché seulement si détection ≠ prévention */}
            {metrics.coverage.by_matrix &&
             metrics.coverage.by_matrix.detection.evaluated !== metrics.coverage.by_matrix.prevention.evaluated && (
              <dl className="mt-2 space-y-0.5 text-xs" data-testid="coverage-by-matrix">
                <div className="flex justify-between">
                  <dt className="text-[var(--color-text-secondary)]">{t('metrics.by_matrix_detection', { ns: 'ui' })}</dt>
                  <dd className="tabular-nums text-[var(--color-text-primary)]">
                    {metrics.coverage.by_matrix.detection.evaluated}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-[var(--color-text-secondary)]">{t('metrics.by_matrix_prevention', { ns: 'ui' })}</dt>
                  <dd className="tabular-nums text-[var(--color-text-primary)]">
                    {metrics.coverage.by_matrix.prevention.evaluated}
                  </dd>
                </div>
              </dl>
            )}
          </div>
        </Panel>

        {/* Inconnus + P3 — unattributed_events */}
        <Panel title={t('metrics.unknowns', { ns: 'ui' })}>
          <div data-testid="unknowns-section">
            <p className={`text-2xl font-semibold ${metrics.unknowns.count > 0 ? 'text-[var(--color-text-primary)]' : 'text-[var(--color-sev-ok)]'}`}>
              {metrics.unknowns.count}
            </p>
            {metrics.unknowns.count > 0 && (
              <ul className="mt-2 space-y-0.5 text-xs text-[var(--color-text-secondary)]">
                {metrics.unknowns.reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            )}
            {/* P3 — Événements WAF non corrélés */}
            {metrics.unattributed_events && Object.keys(metrics.unattributed_events).length > 0 && (() => {
              const total = Object.values(metrics.unattributed_events!).reduce((a, b) => a + b, 0)
              return (
                <div
                  className="mt-3 border-t border-[var(--color-border)]/40 pt-2"
                  data-testid="unattributed-events"
                >
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {t('metrics.unattributed_events', { ns: 'ui', count: total })}
                  </p>
                  <ul className="mt-1 space-y-0.5 text-xs text-[var(--color-text-secondary)]">
                    {Object.entries(metrics.unattributed_events!).map(([reason, count]) => (
                      <li key={reason}>{reason} : {count}</li>
                    ))}
                  </ul>
                </div>
              )
            })()}
          </div>
        </Panel>
      </GridLayout>

      {/* Avertissement : télémétrie native absente */}
      {noNativeTelemetry && (
        <div
          role="alert"
          className="rounded-md border border-yellow-700/60 bg-yellow-950/40 px-4 py-3 text-xs text-yellow-300"
          data-testid="no-native-telemetry-warning"
        >
          <p className="font-semibold mb-1">Métriques de détection/prévention non calculables</p>
          <p className="text-yellow-400/80">
            Aucune télémétrie native WAF disponible pour ce run. Les métriques nécessitent
            des événements confirmés par le journal d'audit du WAF (provenance OBSERVED).
            Les décisions affichées ci-dessous sont observées par le runner depuis le code
            HTTP de réponse, sans attestation native.
          </p>
        </div>
      )}

      {/* Section runner-inferred : données disponibles, non certifiées */}
      {metrics.runner_inferred && metrics.runner_inferred.total > 0 && (
        <RunnerInferredSection data={metrics.runner_inferred} />
      )}

      {/* Notes épistémiques */}
      <Panel title={t('metrics.epistemic_notes', { ns: 'ui', defaultValue: 'Notes méthodologiques' })}>
        <div className="space-y-1.5">
          <p className="text-xs text-[var(--color-text-secondary)]" data-testid="note-403">
            {t('metrics.403_not_proof', { ns: 'ui' })}
          </p>
          <p className="text-xs text-[var(--color-text-secondary)]" data-testid="note-no-waf-event">
            {t('metrics.no_waf_event_not_proof', { ns: 'ui' })}
          </p>
        </div>
      </Panel>
    </>
  )
}

// ── RunnerInferredSection ──────────────────────────────────────────────────────

const DECISION_LABEL: Record<string, string> = {
  blocked: 'Bloqué',
  allowed: 'Autorisé',
  detected: 'Détecté',
  unknown: 'Inconnu',
}

const CLASSIFICATION_LABEL: Record<string, string> = {
  malicious: 'Malveillant',
  benign: 'Bénin',
  ambiguous: 'Ambigu',
  unknown: 'Non classifié',
}

function RunnerInferredSection({ data }: { data: RunnerInferred }) {
  const classifications = Object.entries(data.by_classification)

  return (
    <Panel
      title="Observations runner (non certifiées)"
    >
      <div className="space-y-3" data-testid="runner-inferred-section">
        <p className="text-xs text-yellow-400/80 leading-relaxed" data-testid="runner-inferred-note">
          {data.note}
        </p>

        {/* Comptage par décision */}
        <div className="flex flex-wrap gap-3">
          {Object.entries(data.by_decision).map(([decision, count]) => (
            <div
              key={decision}
              className="flex items-center gap-1.5 rounded border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-1.5"
              data-testid={`runner-decision-${decision}`}
            >
              <span className="text-xs text-[var(--color-text-secondary)]">
                {DECISION_LABEL[decision] ?? decision}
              </span>
              <span className="text-sm font-semibold tabular-nums text-[var(--color-text-primary)]">
                {count}
              </span>
            </div>
          ))}
        </div>

        {/* Répartition par classification */}
        {classifications.length > 0 && (
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs text-[var(--color-text-secondary)]">
              <thead>
                <tr className="border-b border-[var(--color-border)]">
                  <th className="py-1 pr-4 text-left font-medium">Classification</th>
                  {Object.keys(data.by_decision).map(d => (
                    <th key={d} className="py-1 px-2 text-right font-medium">
                      {DECISION_LABEL[d] ?? d}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {classifications.map(([classification, decisions]) => (
                  <tr key={classification} className="border-b border-[var(--color-border)]/40">
                    <td className="py-1 pr-4">{CLASSIFICATION_LABEL[classification] ?? classification}</td>
                    {Object.keys(data.by_decision).map(d => (
                      <td key={d} className="py-1 px-2 text-right tabular-nums text-[var(--color-text-primary)]">
                        {decisions[d] ?? 0}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Panel>
  )
}

// ── MetricRow ─────────────────────────────────────────────────────────────────

function MetricRow({
  label,
  metric,
  testIdPrefix,
  naMessage,
}: {
  label: string
  metric: MetricValue
  testIdPrefix: string
  naMessage?: string
}) {
  const { t } = useTranslation('ui')

  return (
    <div className="flex items-center justify-between text-sm" data-testid={testIdPrefix}>
      <span className="text-[var(--color-text-secondary)]">{label}</span>
      {metric.value !== null ? (
        <span
          className="font-semibold text-[var(--color-text-primary)] tabular-nums"
          data-testid={`${testIdPrefix}-value`}
        >
          {(metric.value * 100).toFixed(1)} %
          <span className="ml-1 text-xs font-normal text-[var(--color-text-secondary)]">
            ({metric.numerator}/{metric.denominator})
          </span>
        </span>
      ) : (
        <span
          className="text-right text-[var(--color-text-secondary)]"
          data-testid={`${testIdPrefix}-na`}
          data-na-reason={metric.na_reason ?? undefined}
        >
          {t('common.na')}
          {naMessage && (
            <span className="ml-1 text-xs">{naMessage}</span>
          )}
        </span>
      )}
    </div>
  )
}

// ── LatencyColumn ─────────────────────────────────────────────────────────────

function LatencyColumn({
  label,
  data,
  testId,
}: {
  label: string
  data: LatencyGroup
  testId: string
}) {
  const { t } = useTranslation(['ui', 'domains'])

  return (
    <div
      className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] p-3 space-y-2"
      data-testid={testId}
    >
      <p className="text-xs font-semibold text-[var(--color-text-primary)]">{label}</p>

      {data.low_sample && (
        <p
          className="text-xs text-yellow-400"
          data-testid={`${testId}-low-sample`}
        >
          {t('metrics.low_sample_warning', { ns: 'ui' })}
        </p>
      )}

      <dl className="space-y-1 text-xs">
        {(
          [
            { key: 'p50', value: data.p50 },
            { key: 'p95', value: data.p95 },
            { key: 'p99', value: data.p99 },
          ] as const
        ).map(({ key, value }) => (
          <div key={key} className="flex justify-between">
            <dt className="text-[var(--color-text-secondary)]">
              {t(`metrics.${key}`, { ns: 'domains' })}
            </dt>
            <dd className="tabular-nums text-[var(--color-text-primary)]">
              {value !== null ? `${parseFloat(value.toFixed(3))} ms` : t('common.na', { ns: 'ui' })}
            </dd>
          </div>
        ))}
      </dl>

      <p className="text-xs text-[var(--color-text-secondary)]">
        {t('metrics.sample_size', { ns: 'ui' })}: {data.sample_size}
      </p>
    </div>
  )
}

// ── Mode expérience comparative ───────────────────────────────────────────────

function normalizeExperimentMetrics(raw: unknown): ExperimentComparison[] {
  const r = raw as Record<string, unknown>
  const comparisons = (r.comparisons as Record<string, unknown>[]) ?? []
  return comparisons.map((c) => ({
    paths: (c.paths as [string, string]) ?? ['?', '?'],
    run_ids: (c.run_ids as [string, string]) ?? ['', ''],
    comparability: (c.comparability as string) ?? 'not_comparable',
    comparabilityReasons: (c.comparabilityReasons as string[]) ?? [],
    relative_overhead: c.relative_overhead as OverheadData | undefined,
  }))
}

function ExperimentBenchmark({ experiment }: { experiment: ExperimentData }) {
  const experimentMetricsState = useData<unknown>(
    `/api/experiments/${experiment.id}/metrics`,
    simulatedExperimentMetrics,
  )

  const experimentComparisons: ExperimentComparison[] =
    experimentMetricsState.status === 'ok'
      ? (IS_SIMULATED
          ? (experimentMetricsState.data as ExperimentMetricsData).comparisons
          : normalizeExperimentMetrics(experimentMetricsState.data))
      : []

  const completedRuns = (experiment.runs ?? [])
    .filter((r) => r.status === 'COMPLETED')
    .sort((a, b) => (a.experimentOrder ?? 0) - (b.experimentOrder ?? 0))

  if (completedRuns.length === 0) {
    return (
      <div
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-6 py-8 text-center"
        data-testid="experiment-no-completed"
      >
        <p className="text-sm text-[var(--color-text-primary)] font-medium mb-1">
          Aucun run terminé dans cette expérience
        </p>
        <p className="text-xs text-[var(--color-text-secondary)]">
          Les métriques de comparaison seront disponibles une fois au moins 2 runs terminés.
        </p>
      </div>
    )
  }

  if (completedRuns.length === 1) {
    return (
      <div data-testid="experiment-single-run" className="space-y-4">
        <div className="rounded-md border border-yellow-700/60 bg-yellow-950/40 px-4 py-2 text-xs text-yellow-400">
          1 run terminé sur {experiment.runs.length} — comparaison disponible à partir de 2 runs terminés.
        </div>
        <ExperimentSingleRunMetrics runId={completedRuns[0].id} adapterType={completedRuns[0].adapterType} />
      </div>
    )
  }

  // 2+ runs terminés : afficher toutes les paires consécutives
  const pairs: [RunSummary, RunSummary][] = []
  for (let i = 0; i < completedRuns.length - 1; i++) {
    pairs.push([completedRuns[i], completedRuns[i + 1]])
  }

  return (
    <div data-testid="experiment-compare" className="space-y-6">
      <div className="text-xs text-[var(--color-text-secondary)]">
        {completedRuns.length} runs terminés sur {experiment.runs.length} — {pairs.length} comparaison{pairs.length > 1 ? 's' : ''} disponible{pairs.length > 1 ? 's' : ''}.
      </div>
      {pairs.map(([runA, runB]) => (
        <ExperimentRunPair
          key={`${runA.id}-${runB.id}`}
          runA={runA}
          runB={runB}
          experimentComparisons={experimentComparisons}
        />
      ))}
    </div>
  )
}

// ── Run unique dans le contexte expérience ────────────────────────────────────

function ExperimentSingleRunMetrics({ runId, adapterType }: { runId: string; adapterType: string }) {
  const metricsState = useData<unknown>(
    `/api/runs/${runId}/metrics`,
    simulatedMetrics,
  )

  return (
    <Panel title={`Run — ${wafLabel(adapterType)}`}>
      {metricsState.status === 'loading' && (
        <div className="h-16 animate-pulse rounded bg-[var(--color-bg-elevated)]" />
      )}
      {metricsState.status === 'error' && (
        <p className="text-xs text-[var(--color-sev-critical)]">
          {(metricsState as { status: 'error'; message: string }).message}
        </p>
      )}
      {metricsState.status === 'ok' && (
        <BenchmarkContent
          metrics={IS_SIMULATED ? (metricsState.data as MetricsData) : normalizeMetrics(metricsState.data)}
        />
      )}
    </Panel>
  )
}

// ── Paire de runs comparés ────────────────────────────────────────────────────

function ExperimentRunPair({
  runA,
  runB,
  experimentComparisons = [],
}: {
  runA: RunSummary
  runB: RunSummary
  experimentComparisons?: ExperimentComparison[]
}) {
  const compareState = useData<unknown>(
    `/api/runs/${runA.id}/compare/${runB.id}`,
    simulatedCompare,
  )

  // P4 — Trouver la comparaison d'overhead correspondant à cette paire
  const matchingComparison = experimentComparisons.find(
    (c) =>
      (c.run_ids[0] === runA.id && c.run_ids[1] === runB.id) ||
      (c.run_ids[0] === runB.id && c.run_ids[1] === runA.id),
  )
  const overhead = matchingComparison?.relative_overhead ?? null
  // Chemin de la paire (ex: "A vs C") pour le libellé de l'overhead
  const overheadPath = matchingComparison
    ? `${matchingComparison.paths[0]} vs ${matchingComparison.paths[1]}`
    : null

  return (
    <div data-testid={`compare-pair-${runA.id}-${runB.id}`} className="space-y-3">
      {compareState.status === 'loading' && (
        <div className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]" />
      )}
      {compareState.status === 'error' && (
        <div role="alert" className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]">
          {(compareState as { status: 'error'; message: string }).message}
        </div>
      )}
      {compareState.status === 'ok' && (
        <CompareTable
          compare={IS_SIMULATED ? (compareState.data as CompareResult) : normalizeCompare(compareState.data)}
          labelA={wafLabel(runA.adapterType)}
          labelB={wafLabel(runB.adapterType)}
          overhead={overhead}
          overheadPath={overheadPath}
        />
      )}
    </div>
  )
}

// ── Tableau comparatif ────────────────────────────────────────────────────────

const COMPARABILITY_BADGE: Record<string, { label: string; cls: string }> = {
  comparable: {
    label: 'Comparable',
    cls: 'border-green-700/60 bg-green-950/40 text-green-400',
  },
  comparable_with_reservations: {
    label: 'Comparable avec réserves',
    cls: 'border-yellow-700/60 bg-yellow-950/40 text-yellow-400',
  },
  not_comparable: {
    label: 'Non comparable',
    cls: 'border-red-700/60 bg-red-950/40 text-[var(--color-sev-critical)]',
  },
}

function CompareTable({
  compare,
  labelA,
  labelB,
  overhead = null,
  overheadPath = null,
}: {
  compare: CompareResult
  labelA: string
  labelB: string
  overhead?: OverheadData | null
  overheadPath?: string | null
}) {
  const { t } = useTranslation(['ui'])
  const badge = COMPARABILITY_BADGE[compare.comparability.status] ?? COMPARABILITY_BADGE.not_comparable
  const hasReservations = compare.comparability.reasons.length > 0

  const rows: { label: string; a: MetricValue; b: MetricValue; testId: string }[] = [
    {
      label: 'Rappel détection',
      a: compare.metrics_a.detection.recall,
      b: compare.metrics_b.detection.recall,
      testId: 'cmp-recall-det',
    },
    {
      label: 'FPR détection',
      a: compare.metrics_a.detection.fpr,
      b: compare.metrics_b.detection.fpr,
      testId: 'cmp-fpr-det',
    },
    {
      label: 'Rappel prévention',
      a: compare.metrics_a.prevention.recall,
      b: compare.metrics_b.prevention.recall,
      testId: 'cmp-recall-prev',
    },
    {
      label: 'FPR prévention',
      a: compare.metrics_a.prevention.fpr,
      b: compare.metrics_b.prevention.fpr,
      testId: 'cmp-fpr-prev',
    },
  ]

  // D3 — Variables d'étude (adapter_type, paranoia_level, mode WAF)
  const studyVarDiffs = compare.study_variable_differences ?? {}
  const hasStudyVars = Object.keys(studyVarDiffs).length > 0

  return (
    <Panel title="Comparaison">
      <div className="space-y-3" data-testid="compare-table">
        {/* Badge comparabilité */}
        <div
          className="flex flex-wrap items-center gap-2"
          data-testid={compare.comparability.status === 'not_comparable' ? 'not-comparable-warning' : undefined}
        >
          <span
            className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${badge.cls}`}
            data-testid="compare-comparability-badge"
          >
            {badge.label}
          </span>
          {hasReservations && (
            <span className="text-xs text-[var(--color-text-secondary)]">
              {compare.comparability.reasons.join(', ')}
            </span>
          )}
        </div>

        {/* D3 — Variables d'étude identifiées */}
        {hasStudyVars && (
          <div className="text-xs text-[var(--color-text-secondary)]" data-testid="study-variable-differences">
            <span className="font-medium text-[var(--color-text-primary)]">Variable étudiée : </span>
            {Object.entries(studyVarDiffs).map(([key, diff], i) => (
              <span key={key}>
                {i > 0 && ', '}
                {key} ({diff.a} → {diff.b})
              </span>
            ))}
          </div>
        )}

        {/* Tableau côte à côte */}
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs" data-testid="compare-metrics-table">
            <thead>
              <tr className="border-b border-[var(--color-border)]">
                <th className="py-2 pr-4 text-left font-medium text-[var(--color-text-secondary)]">Métrique</th>
                <th className="py-2 px-3 text-right font-medium text-[var(--color-text-primary)]">{labelA}</th>
                <th className="py-2 px-3 text-right font-medium text-[var(--color-text-primary)]">{labelB}</th>
                <th className="py-2 pl-3 text-right font-medium text-[var(--color-text-secondary)]">Δ</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const valA = row.a?.value
                const valB = row.b?.value
                const delta = valA !== null && valA !== undefined && valB !== null && valB !== undefined
                  ? valB - valA
                  : null
                const deltaStr = delta !== null
                  ? `${delta >= 0 ? '+' : ''}${(delta * 100).toFixed(1)} pp`
                  : '—'
                const deltaColor = delta === null
                  ? 'text-[var(--color-text-secondary)]'
                  : delta > 0
                  ? 'text-green-400'
                  : delta < 0
                  ? 'text-[var(--color-sev-critical)]'
                  : 'text-[var(--color-text-secondary)]'

                return (
                  <tr key={row.testId} className="border-b border-[var(--color-border)]/40" data-testid={row.testId}>
                    <td className="py-1.5 pr-4 text-[var(--color-text-secondary)]">{row.label}</td>
                    <td className="py-1.5 px-3 text-right tabular-nums text-[var(--color-text-primary)]">
                      {valA !== null && valA !== undefined ? `${(valA * 100).toFixed(1)} %` : '—'}
                    </td>
                    <td className="py-1.5 px-3 text-right tabular-nums text-[var(--color-text-primary)]">
                      {valB !== null && valB !== undefined ? `${(valB * 100).toFixed(1)} %` : '—'}
                    </td>
                    <td className={`py-1.5 pl-3 text-right tabular-nums ${deltaColor}`}>
                      {deltaStr}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>

        {/* P4 — Surcoût WAF (overhead pairé depuis /experiments/{id}/metrics) */}
        {overhead !== null && (
          <div
            className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-3 py-2 space-y-1"
            data-testid="waf-overhead"
          >
            <p className="text-xs font-semibold text-[var(--color-text-primary)]">
              {t('metrics.overhead_section', { ns: 'ui', path: overheadPath ?? '?' })}
            </p>
            {overhead.value !== null ? (
              <p className="text-sm tabular-nums text-[var(--color-text-primary)]" data-testid="waf-overhead-value">
                {t('metrics.overhead_value', {
                  ns: 'ui',
                  sign: overhead.value >= 0 ? '+' : '',
                  pct: (overhead.value * 100).toFixed(1),
                  n: overhead.sample_size,
                })}
              </p>
            ) : (
              <p className="text-xs text-[var(--color-text-secondary)]" data-testid="waf-overhead-na">
                {t('metrics.overhead_na', { ns: 'ui', reason: overhead.na_reason ?? 'no_comparable_pairs' })}
              </p>
            )}
            <p className="text-xs text-[var(--color-text-secondary)]">
              {t('metrics.overhead_note', { ns: 'ui' })}
            </p>
          </div>
        )}

        <p className="text-xs text-[var(--color-text-secondary)]">
          Δ = valeur B − valeur A. pp = point de pourcentage. HTTP 403 ≠ blocage WAF prouvé.
        </p>
      </div>
    </Panel>
  )
}
