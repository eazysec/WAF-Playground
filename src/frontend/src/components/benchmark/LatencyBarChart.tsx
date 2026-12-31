// src/frontend/src/components/benchmark/LatencyBarChart.tsx — F88
// Visualisation barres P50/P95/P99 par bucket de latence.
// ECharts SVG renderer + table sr-only pour accessibilité et tests Playwright.
// Réutilisé par F90 (N séries multi-runs).

import ReactECharts from 'echarts-for-react'

export interface LatencyGroup {
  p50: number | null
  p95: number | null
  p99: number | null
  sample_size: number
  low_sample: boolean
  percentile_method: string
}

export interface RunLatencyData {
  name: string
  blocked: LatencyGroup
  passing: LatencyGroup
  error: LatencyGroup
}

interface LatencyBarChartProps {
  runs: RunLatencyData[]
  title?: string
}

const BUCKET_LABELS: Record<'blocked' | 'passing' | 'error', string> = {
  blocked: 'Bloquées',
  passing: 'Passantes',
  error: 'Erreur',
}

type Bucket = 'blocked' | 'passing' | 'error'
type PField = 'p50' | 'p95' | 'p99'

const TABLE_ROWS: Array<{ bucket: Bucket; p: number; field: PField }> = [
  { bucket: 'blocked', p: 50, field: 'p50' },
  { bucket: 'blocked', p: 95, field: 'p95' },
  { bucket: 'blocked', p: 99, field: 'p99' },
  { bucket: 'passing', p: 50, field: 'p50' },
  { bucket: 'passing', p: 95, field: 'p95' },
  { bucket: 'passing', p: 99, field: 'p99' },
  { bucket: 'error', p: 50, field: 'p50' },
  { bucket: 'error', p: 95, field: 'p95' },
  { bucket: 'error', p: 99, field: 'p99' },
]

function formatMs(v: number | null): string {
  return v !== null ? `${parseFloat(v.toFixed(3))} ms` : 'N/A'
}

export function LatencyBarChart({ runs, title }: LatencyBarChartProps) {
  if (runs.length === 0) return null

  const hasLowSample = runs.some(
    (r) => r.blocked.low_sample || r.passing.low_sample || r.error.low_sample,
  )

  const xData = TABLE_ROWS.map((row) => `${BUCKET_LABELS[row.bucket]} P${row.p}`)

  const option = {
    tooltip: { trigger: 'axis' as const },
    legend: runs.length > 1 ? { data: runs.map((r) => r.name) } : undefined,
    xAxis: {
      type: 'category' as const,
      data: xData,
      axisLabel: { rotate: 30, fontSize: 10 },
    },
    yAxis: { type: 'value' as const, name: 'ms', minInterval: 1 },
    series: runs.map((run) => ({
      name: run.name,
      type: 'bar' as const,
      data: TABLE_ROWS.map((row) => {
        const v = run[row.bucket][row.field]
        return v !== null ? v : null
      }),
    })),
  }

  return (
    <div data-testid="latency-bar-chart">
      {title && (
        <p className="text-xs font-medium text-[var(--color-text-primary)] mb-2">{title}</p>
      )}
      {hasLowSample && (
        <p
          className="text-xs text-yellow-400 mb-2"
          data-testid="latency-bar-chart-low-sample"
        >
          Échantillon faible — interpréter avec précaution
        </p>
      )}
      <div aria-hidden="true">
        <ReactECharts
          option={option}
          opts={{ renderer: 'svg' }}
          style={{ height: 240, width: '100%' }}
        />
      </div>
      {/* Table sr-only : accessible et testable sans dépendance ECharts DOM */}
      <table
        className="sr-only"
        data-testid="latency-bar-chart-table"
        aria-label="Latences en ms par bucket et percentile"
      >
        <thead>
          <tr>
            <th scope="col">Bucket · Percentile</th>
            {runs.map((r) => (
              <th key={r.name} scope="col">
                {r.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {TABLE_ROWS.map((row) => (
            <tr
              key={`${row.bucket}-${row.p}`}
              data-testid={`latency-bar-row-${row.bucket}-p${row.p}`}
            >
              <td>
                {BUCKET_LABELS[row.bucket]} P{row.p}
              </td>
              {runs.map((run) => (
                <td
                  key={run.name}
                  data-testid={`latency-bar-cell-${row.bucket}-p${row.p}-${runs.indexOf(run)}`}
                >
                  {formatMs(run[row.bucket][row.field])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
