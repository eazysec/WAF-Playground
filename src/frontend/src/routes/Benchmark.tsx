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
import { simulatedMetrics } from '@/fixtures/index'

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

interface MetricsData {
  run_id: string
  detection: { recall: MetricValue; fpr: MetricValue }
  prevention: { recall: MetricValue; fpr: MetricValue }
  latencies: { blocked: LatencyGroup; passing: LatencyGroup; error: LatencyGroup }
  unknowns: { count: number; reasons: string[] }
  coverage: { covered: number; total: number }
  data_completeness: string
  comparability?: { status: string; reasons: string[] }
}

// ── Composant principal ────────────────────────────────────────────────────────

export default function Benchmark() {
  const { t } = useTranslation(['ui', 'domains'])
  const [searchParams] = useSearchParams()
  const runId = searchParams.get('run') ?? 'run-demo-01'

  const metricsState = useData<MetricsData>(
    `/api/runs/${runId}/metrics`,
    simulatedMetrics as unknown as MetricsData,
  )

  return (
    <main className="flex-1 p-6 space-y-6">
      <h1 className="text-xl font-semibold text-[var(--color-text-primary)]">
        {t('metrics.title', { ns: 'ui' })}
      </h1>

      {metricsState.status === 'loading' && (
        <div
          className="h-32 animate-pulse rounded-md bg-[var(--color-bg-elevated)]"
          data-testid="metrics-loading"
        />
      )}

      {metricsState.status === 'error' && (
        <div
          role="alert"
          className="rounded-md border border-red-700/60 bg-red-950/40 px-4 py-3 text-sm text-[var(--color-sev-critical)]"
          data-testid="metrics-error"
        >
          {metricsState.message}
        </div>
      )}

      {metricsState.status === 'ok' && (
        <BenchmarkContent metrics={metricsState.data} />
      )}
    </main>
  )
}

// ── Contenu principal (état ok) ───────────────────────────────────────────────

function BenchmarkContent({ metrics }: { metrics: MetricsData }) {
  const { t } = useTranslation(['ui', 'domains'])
  const isNotComparable = metrics.comparability?.status === 'not_comparable'
  const isPartial = metrics.data_completeness === 'partial'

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

      {/* Complétude — valeur traduite pour éviter le mélange de langues */}
      <p className="text-xs text-[var(--color-text-secondary)]" data-testid="data-completeness-value">
        {t('reports.completeness', {
          ns: 'ui',
          value: isPartial
            ? t('reports.completeness_partial', { ns: 'ui', defaultValue: 'Partielle' })
            : metrics.data_completeness === 'complete'
            ? t('reports.completeness_complete', { ns: 'ui', defaultValue: 'Complète' })
            : metrics.data_completeness,
        })}
      </p>
      {isPartial && (
        <p
          role="alert"
          className="text-xs text-yellow-400"
          data-testid="data-completeness-partial"
        >
          {t('metrics.low_sample_warning', { ns: 'ui', defaultValue: 'Certaines données sont absentes — résultats à interpréter avec précaution.' })}
        </p>
      )}

      {/* Notes épistémiques */}
      <div className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] px-4 py-3 space-y-1">
        <p className="text-xs text-[var(--color-text-secondary)]" data-testid="note-403">
          {t('metrics.403_not_proof', { ns: 'ui' })}
        </p>
        <p className="text-xs text-[var(--color-text-secondary)]" data-testid="note-no-waf-event">
          {t('metrics.no_waf_event_not_proof', { ns: 'ui' })}
        </p>
      </div>

      {/* Matrice de détection */}
      <section
        aria-label={t('metrics.detection_matrix', { ns: 'ui' })}
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4 space-y-2"
        data-testid="detection-matrix"
      >
        <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
          {t('metrics.detection_matrix', { ns: 'ui' })}
        </h2>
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
      </section>

      {/* Matrice de prévention */}
      <section
        aria-label={t('metrics.prevention_matrix', { ns: 'ui' })}
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4 space-y-2"
        data-testid="prevention-matrix"
      >
        <h2 className="text-sm font-semibold text-[var(--color-text-primary)]">
          {t('metrics.prevention_matrix', { ns: 'ui' })}
        </h2>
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
      </section>

      {/* Latences — 3 colonnes distinctes */}
      <section
        aria-label={t('metrics.latencies', { ns: 'ui' })}
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4"
        data-testid="latencies-section"
      >
        <h2 className="text-sm font-semibold text-[var(--color-text-primary)] mb-3">
          {t('metrics.latencies', { ns: 'ui' })}
        </h2>
        <div className="grid grid-cols-3 gap-4 overflow-x-auto">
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
      </section>

      {/* Inconnus */}
      {metrics.unknowns.count > 0 && (
        <section
          className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4"
          data-testid="unknowns-section"
        >
          <h2 className="text-sm font-semibold text-[var(--color-text-primary)] mb-2">
            {t('metrics.unknowns', { ns: 'ui' })}
          </h2>
          <p className="text-sm text-[var(--color-text-primary)]">{metrics.unknowns.count}</p>
          <ul className="mt-1 space-y-0.5 text-xs text-[var(--color-text-secondary)]">
            {metrics.unknowns.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Couverture */}
      <section
        className="rounded-md border border-[var(--color-border)] bg-[var(--color-bg-surface)] p-4"
        data-testid="coverage-section"
      >
        <h2 className="text-sm font-semibold text-[var(--color-text-primary)] mb-2">
          {t('metrics.coverage', { ns: 'ui' })}
        </h2>
        <p className="text-sm text-[var(--color-text-primary)]">
          {metrics.coverage.covered} / {metrics.coverage.total}
        </p>
      </section>
    </>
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
    <div className="flex items-center justify-between text-xs" data-testid={testIdPrefix}>
      <span className="text-[var(--color-text-secondary)]">{label}</span>
      {metric.value !== null ? (
        <span
          className="text-[var(--color-text-primary)] tabular-nums"
          data-testid={`${testIdPrefix}-value`}
        >
          {(metric.value * 100).toFixed(1)} % ({metric.numerator}/{metric.denominator})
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
      className="rounded border border-[var(--color-border)] p-3 space-y-1"
      data-testid={testId}
    >
      <p className="text-xs font-medium text-[var(--color-text-primary)]">{label}</p>

      {data.low_sample && (
        <p
          className="text-xs text-yellow-400"
          data-testid={`${testId}-low-sample`}
        >
          {t('metrics.low_sample_warning', { ns: 'ui' })}
        </p>
      )}

      <dl className="space-y-0.5 text-xs">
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
      <p className="text-xs text-[var(--color-text-secondary)]">
        {t('metrics.percentile_method', { ns: 'domains' })}: {data.percentile_method}
      </p>
    </div>
  )
}
