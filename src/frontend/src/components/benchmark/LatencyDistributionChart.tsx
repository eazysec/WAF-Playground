// src/frontend/src/components/benchmark/LatencyDistributionChart.tsx — F89
// Distribution des percentiles P10→P99 pour un bucket de latence.
// ECharts ligne (SVG renderer) + table sr-only pour tests Playwright.

import ReactECharts from 'echarts-for-react'
import { useData } from '@/hooks/useData'

interface DistributionPoint {
  percentile: number
  value: number | null
  sample_size: number
}

interface DistributionData {
  run_id: string
  bucket: string
  distribution: DistributionPoint[]
}

const BUCKET_LABEL: Record<string, string> = {
  blocked: 'Bloquées',
  passed: 'Passantes',
  error: 'Erreur',
}

interface LatencyDistributionChartProps {
  runId: string
  bucket?: 'blocked' | 'passed' | 'error'
}

export function LatencyDistributionChart({
  runId,
  bucket = 'passed',
}: LatencyDistributionChartProps) {
  const state = useData<DistributionData>(
    `/api/runs/${runId}/latency-distribution?bucket=${bucket}`,
    null,
  )

  if (state.status === 'loading') {
    return (
      <div
        className="h-32 animate-pulse rounded-lg bg-[var(--color-bg-elevated)]"
        data-testid="latency-dist-loading"
      />
    )
  }

  if (state.status === 'error') {
    return (
      <p
        className="text-xs text-[var(--color-sev-critical)]"
        data-testid="latency-dist-error"
      >
        {(state as { status: 'error'; message: string }).message}
      </p>
    )
  }

  const distribution = Array.isArray(state.data?.distribution) ? state.data.distribution : []
  const bucketLabel = BUCKET_LABEL[bucket] ?? bucket

  if (distribution.length === 0) {
    return (
      <p
        className="text-xs text-[var(--color-text-secondary)]"
        data-testid="latency-dist-empty"
      >
        Aucune donnée disponible pour ce bucket.
      </p>
    )
  }

  const xLabels = distribution.map((d) => `P${d.percentile}`)
  const yValues = distribution.map((d) => d.value)

  const option = {
    tooltip: {
      trigger: 'axis' as const,
      formatter: (params: unknown) => {
        const p = params as Array<{ name: string; value: number | null }>
        const v = p[0]?.value
        return `${p[0]?.name} : ${v !== null && v !== undefined ? `${parseFloat(v.toFixed(3))} ms` : 'N/A'}`
      },
    },
    xAxis: { type: 'category' as const, data: xLabels },
    yAxis: { type: 'value' as const, name: 'ms', minInterval: 1 },
    series: [
      {
        name: bucketLabel,
        type: 'line' as const,
        data: yValues,
        connectNulls: false,
        smooth: false,
      },
    ],
  }

  return (
    <div data-testid="latency-dist-chart">
      <div aria-hidden="true">
        <ReactECharts
          option={option}
          opts={{ renderer: 'svg' }}
          style={{ height: 180, width: '100%' }}
        />
      </div>
      {/* Table sr-only pour tests et accessibilité */}
      <table
        className="sr-only"
        data-testid="latency-dist-table"
        aria-label={`Distribution latences ${bucketLabel} en ms`}
      >
        <thead>
          <tr>
            <th scope="col">Percentile</th>
            <th scope="col">Latence</th>
          </tr>
        </thead>
        <tbody>
          {distribution.map((d) => (
            <tr
              key={d.percentile}
              data-testid={`latency-dist-row-p${d.percentile}`}
            >
              <td>P{d.percentile}</td>
              <td data-testid={`latency-dist-value-p${d.percentile}`}>
                {d.value !== null ? `${parseFloat(d.value.toFixed(3))} ms` : 'N/A'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
