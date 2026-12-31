// Tests T-F90 — LatencyScatterChart + multi-runs URL parsing (7 tests)

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { LatencyScatterChart } from '@/components/benchmark/LatencyScatterChart'
import { LatencyBarChart } from '@/components/benchmark/LatencyBarChart'
import type { ScatterPoint } from '@/components/benchmark/LatencyScatterChart'
import type { RunLatencyData } from '@/components/benchmark/LatencyBarChart'

// ── Helpers ───────────────────────────────────────────────────────────────────

function parseRunsParam(search: string): string[] {
  const params = new URLSearchParams(search)
  const raw = params.get('runs') ?? ''
  return raw.split(',').filter(Boolean).slice(0, 8)
}

const makePoint = (overrides: Partial<ScatterPoint> = {}): ScatterPoint => ({
  runId: 'run-1',
  label: 'Run 1',
  adapterType: 'modsecurity-crs',
  recallDetection: 0.85,
  p50PassingMs: 12,
  ...overrides,
})

const makeLatencyGroup = (p50: number | null = 10) => ({
  p50,
  p95: null,
  p99: null,
  sample_size: 10,
  low_sample: false,
  percentile_method: 'linear',
})

// ── T-F90-01 : Parse ?runs=id1,id2 → 2 runIds ────────────────────────────────

describe('T-F90-01 — Parse ?runs=id1,id2 → 2 runIds', () => {
  it('extrait 2 IDs depuis le paramètre runs', () => {
    const ids = parseRunsParam('?runs=abc123,def456')
    expect(ids).toHaveLength(2)
    expect(ids[0]).toBe('abc123')
    expect(ids[1]).toBe('def456')
  })
})

// ── T-F90-02 : Limite 8 : ?runs=id1,...,id9 → 8 seulement ───────────────────

describe('T-F90-02 — Limite 8 runs : id9 ignoré', () => {
  it('tronque à 8 si plus de 8 IDs', () => {
    const nine = Array.from({ length: 9 }, (_, i) => `run${i}`).join(',')
    const ids = parseRunsParam(`?runs=${nine}`)
    expect(ids).toHaveLength(8)
  })
})

// ── T-F90-03 : ScatterChart null recall → "N/A" dans table ───────────────────

describe('T-F90-03 — ScatterChart null recall → "N/A"', () => {
  it('recallDetection=null → "N/A" dans la table, jamais "0.0 %"', () => {
    const point = makePoint({ recallDetection: null })
    render(<LatencyScatterChart points={[point]} />)
    const cell = screen.getByTestId('scatter-recall-0')
    expect(cell.textContent).toBe('N/A')
    expect(cell.textContent).not.toBe('0.0 %')
  })
})

// ── T-F90-04 : ScatterChart null P50 → "N/A" dans table ──────────────────────

describe('T-F90-04 — ScatterChart null P50 passante → "N/A"', () => {
  it('p50PassingMs=null → "N/A" dans la table, jamais "0 ms"', () => {
    const point = makePoint({ p50PassingMs: null })
    render(<LatencyScatterChart points={[point]} />)
    const cell = screen.getByTestId('scatter-p50-0')
    expect(cell.textContent).toBe('N/A')
    expect(cell.textContent).not.toBe('0 ms')
  })
})

// ── T-F90-05 : 2 adapterTypes → 2 encodages distincts ───────────────────────

describe('T-F90-05 — 2 adapterTypes → 2 valeurs distinctes dans la table', () => {
  it('les 2 adapterTypes sont présents dans la table scatter', () => {
    const p1 = makePoint({ runId: 'r1', label: 'Run A', adapterType: 'modsecurity-crs' })
    const p2 = makePoint({ runId: 'r2', label: 'Run B', adapterType: 'coraza-crs' })
    render(<LatencyScatterChart points={[p1, p2]} />)
    expect(screen.getByTestId('scatter-adapter-0').textContent).toBe('modsecurity-crs')
    expect(screen.getByTestId('scatter-adapter-1').textContent).toBe('coraza-crs')
  })
})

// ── T-F90-06 : LatencyBarChart 3 séries → 3 colonnes dans la table ───────────

describe('T-F90-06 — LatencyBarChart 3 séries → 3 colonnes dans la table', () => {
  it('la table a 4 colonnes header (Bucket · Percentile + 3 séries)', () => {
    const runs: RunLatencyData[] = [
      { name: 'Run A', blocked: makeLatencyGroup(10), passing: makeLatencyGroup(8), error: makeLatencyGroup(null) },
      { name: 'Run B', blocked: makeLatencyGroup(12), passing: makeLatencyGroup(9), error: makeLatencyGroup(null) },
      { name: 'Run C', blocked: makeLatencyGroup(15), passing: makeLatencyGroup(11), error: makeLatencyGroup(null) },
    ]
    render(<LatencyBarChart runs={runs} />)
    const table = screen.getByTestId('latency-bar-chart-table')
    const headers = table.querySelectorAll('th')
    // 1 en-tête "Bucket · Percentile" + 3 noms de séries = 4
    expect(headers).toHaveLength(4)
    expect(headers[1].textContent).toBe('Run A')
    expect(headers[2].textContent).toBe('Run B')
    expect(headers[3].textContent).toBe('Run C')
  })
})

// ── T-F90-07 : ScatterChart vide → rendu sans crash ──────────────────────────

describe('T-F90-07 — ScatterChart vide → rendu sans crash', () => {
  it('points=[] → état vide sans exception', () => {
    const { container } = render(<LatencyScatterChart points={[]} />)
    expect(container.querySelector('[data-testid="scatter-empty"]')).toBeTruthy()
  })
})
