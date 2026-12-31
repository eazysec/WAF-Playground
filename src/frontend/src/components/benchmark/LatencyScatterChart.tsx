// src/frontend/src/components/benchmark/LatencyScatterChart.tsx — F90
// Scatter recall × latence P50 passante, encodage couleur par adapterType.
// ECharts scatter (SVG renderer) + table sr-only pour tests.

import ReactECharts from 'echarts-for-react'

export interface ScatterPoint {
  runId: string
  label: string
  adapterType: string
  recallDetection: number | null
  p50PassingMs: number | null
}

interface LatencyScatterChartProps {
  points: ScatterPoint[]
}

const ADAPTER_COLORS: Record<string, string> = {
  'modsecurity-crs': '#3b82f6',   // bleu
  'coraza-crs': '#22c55e',        // vert
  'no-waf': '#6b7280',            // gris
  'generic-http': '#a855f7',      // violet
  'none': '#6b7280',
}

function adapterColor(adapterType: string): string {
  return ADAPTER_COLORS[adapterType] ?? '#94a3b8'
}

export function LatencyScatterChart({ points }: LatencyScatterChartProps) {
  if (points.length === 0) {
    return (
      <p className="text-xs text-[var(--color-text-secondary)]" data-testid="scatter-empty">
        Aucun point à afficher.
      </p>
    )
  }

  // Grouper par adapterType pour la légende
  const adapterTypes = [...new Set(points.map((p) => p.adapterType))]

  const seriesData = adapterTypes.map((adapter) => ({
    name: adapter,
    type: 'scatter' as const,
    data: points
      .filter((p) => p.adapterType === adapter)
      .map((p) => ({
        value: [p.recallDetection ?? null, p.p50PassingMs ?? null] as [number | null, number | null],
        name: p.label,
      })),
    itemStyle: { color: adapterColor(adapter) },
  }))

  const option = {
    tooltip: {
      trigger: 'item' as const,
      formatter: (params: unknown) => {
        const p = params as { name: string; value: [number | null, number | null] }
        const recall = p.value[0] !== null ? `${(p.value[0] * 100).toFixed(1)} %` : 'N/A'
        const lat = p.value[1] !== null ? `${parseFloat(p.value[1].toFixed(3))} ms` : 'N/A'
        return `${p.name}<br/>Rappel : ${recall}<br/>P50 passante : ${lat}`
      },
    },
    legend: { data: adapterTypes },
    xAxis: {
      type: 'value' as const,
      name: 'Rappel détection',
      min: 0,
      max: 1,
      axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(0)} %` },
    },
    yAxis: { type: 'value' as const, name: 'P50 passante (ms)', minInterval: 1 },
    series: seriesData,
  }

  return (
    <div data-testid="scatter-chart">
      <div aria-hidden="true">
        <ReactECharts
          option={option}
          opts={{ renderer: 'svg' }}
          style={{ height: 260, width: '100%' }}
        />
      </div>
      {/* Table sr-only */}
      <table
        className="sr-only"
        data-testid="scatter-table"
        aria-label="Analyse multi-runs : recall vs latence"
      >
        <thead>
          <tr>
            <th scope="col">Run</th>
            <th scope="col">Moteur WAF</th>
            <th scope="col">Rappel détection</th>
            <th scope="col">P50 passante (ms)</th>
          </tr>
        </thead>
        <tbody>
          {points.map((p, i) => (
            <tr key={p.runId} data-testid={`scatter-row-${i}`}>
              <td>{p.label}</td>
              <td data-testid={`scatter-adapter-${i}`}>{p.adapterType}</td>
              <td data-testid={`scatter-recall-${i}`}>
                {p.recallDetection !== null
                  ? `${(p.recallDetection * 100).toFixed(1)} %`
                  : 'N/A'}
              </td>
              <td data-testid={`scatter-p50-${i}`}>
                {p.p50PassingMs !== null ? `${parseFloat(p.p50PassingMs.toFixed(3))} ms` : 'N/A'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
