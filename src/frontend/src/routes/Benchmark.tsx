// src/frontend/src/routes/Benchmark.tsx — Métriques et benchmark (T-07-F)
// UC couverts : UC-MET-001 à UC-MET-005
//
// Affiche les matrices détection/prévention, latences par type d'action,
// section unknowns, couverture, complétude et notes épistémiques.
// comparability=not_comparable → mise en garde, chiffres sans valeur comparative fiable.
// 403 ≠ blocage WAF prouvé. Absence événement WAF ≠ absence de détection.

import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { useData } from '@/hooks/useData'
import { IS_SIMULATED } from '@/lib/dataProvider'
import { simulatedMetrics } from '@/fixtures/index'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { GridLayout } from '@/components/app/GridLayout'

// ── Types ──────────────────────────────────────────────────────────────────────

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
  coverage: { covered: number; total: number }
  data_completeness: string
  comparability?: { status: string; reasons: string[] }
  runner_inferred?: RunnerInferred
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
    },
    data_completeness: (coverage.data_completeness as string) ?? 'unknown',
    runner_inferred: r.runner_inferred as RunnerInferred | undefined,
  }
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function Benchmark() {
  const { t } = useTranslation(['ui', 'domains'])
  const [searchParams] = useSearchParams()
  const runId = searchParams.get('run')

  const metricsState = useData<unknown>(
    `/api/runs/${runId ?? '_'}/metrics`,
    simulatedMetrics,
    { skip: !runId },
  )

  return (
    <main className="flex-1 flex flex-col min-h-0 overflow-x-hidden">
      <PageHeader
        title={t('metrics.title', { ns: 'ui' })}
        subtitle={t('metrics.page_subtitle', {
          ns: 'ui',
          defaultValue: 'Matrices de détection/prévention et latences pour le run sélectionné.',
        })}
      />

      <div className="p-6 space-y-5 max-w-5xl">
        {!runId && (
          <div
            className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-elevated)] px-6 py-8 text-center"
            data-testid="metrics-no-run"
          >
            <p className="text-sm text-[var(--color-text-primary)] font-medium mb-1">
              {t('metrics.no_run_title', { ns: 'ui', defaultValue: 'Aucun run sélectionné' })}
            </p>
            <p className="text-xs text-[var(--color-text-secondary)]">
              {t('metrics.no_run_desc', { ns: 'ui', defaultValue: 'Lancez une campagne depuis Campagnes, puis ouvrez le Benchmark depuis la liste des runs.' })}
            </p>
          </div>
        )}

        {runId && metricsState.status === 'loading' && (
          <div
            className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
            data-testid="metrics-loading"
          />
        )}

        {runId && metricsState.status === 'error' && (
          <div
            role="alert"
            className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
            data-testid="metrics-error"
          >
            {metricsState.message}
          </div>
        )}

        {runId && metricsState.status === 'ok' && (
          <BenchmarkContent
            metrics={
              IS_SIMULATED
                ? (metricsState.data as MetricsData)
                : normalizeMetrics(metricsState.data)
            }
          />
        )}
      </div>
    </main>
  )
}

// ── Contenu principal (état ok) ───────────────────────────────────────────────

function BenchmarkContent({ metrics }: { metrics: MetricsData }) {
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
            />
            <MetricRow
              label={t('metrics.fpr_det', { ns: 'domains' })}
              metric={metrics.detection.fpr}
              testIdPrefix="fpr-det"
            />
          </div>
        </Panel>

        <Panel title={t('metrics.prevention_matrix', { ns: 'ui' })}>
          <div className="space-y-3" data-testid="prevention-matrix">
            <MetricRow
              label={t('metrics.recall_prev', { ns: 'domains' })}
              metric={metrics.prevention.recall}
              testIdPrefix="recall-prev"
            />
            <MetricRow
              label={t('metrics.fpr_prev', { ns: 'domains' })}
              metric={metrics.prevention.fpr}
              testIdPrefix="fpr-prev"
            />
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
      </Panel>

      {/* Couverture + Inconnus */}
      <GridLayout cols="two">
        <Panel title={t('metrics.coverage', { ns: 'ui' })}>
          <p className="text-2xl font-semibold tabular-nums text-[var(--color-text-primary)]" data-testid="coverage-section">
            {metrics.coverage.covered}
            <span className="text-sm font-normal text-[var(--color-text-secondary)]"> / {metrics.coverage.total}</span>
          </p>
        </Panel>

        {metrics.unknowns.count > 0 ? (
          <Panel title={t('metrics.unknowns', { ns: 'ui' })}>
            <div data-testid="unknowns-section">
              <p className="text-2xl font-semibold text-[var(--color-text-primary)]">{metrics.unknowns.count}</p>
              <ul className="mt-2 space-y-0.5 text-xs text-[var(--color-text-secondary)]">
                {metrics.unknowns.reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          </Panel>
        ) : (
          <Panel title={t('metrics.unknowns', { ns: 'ui' })}>
            <p className="text-2xl font-semibold text-[var(--color-sev-ok)]" data-testid="unknowns-section">0</p>
          </Panel>
        )}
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
}: {
  label: string
  metric: MetricValue
  testIdPrefix: string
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
          className="text-[var(--color-text-secondary)]"
          data-testid={`${testIdPrefix}-na`}
        >
          {t('common.na')}
          {metric.na_reason && (
            <span className="ml-1 text-[var(--color-text-secondary)]">
              — {metric.na_reason}
            </span>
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
              {value !== null ? `${value} ms` : t('common.na', { ns: 'ui' })}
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
