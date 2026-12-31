// Tests T-F88 — LatencyBarChart
// 11 tests unitaires couvrant : rendu, table sr-only, null→N/A, N séries, low_sample, etc.

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { LatencyBarChart } from '@/components/benchmark/LatencyBarChart'
import type { RunLatencyData } from '@/components/benchmark/LatencyBarChart'

const makeLatencyGroup = (p50: number | null, p95: number | null, p99: number | null, lowSample = false) => ({
  p50,
  p95,
  p99,
  sample_size: p50 !== null ? 20 : 0,
  low_sample: lowSample,
  percentile_method: 'linear',
})

const sampleRun: RunLatencyData = {
  name: 'ModSecurity',
  blocked: makeLatencyGroup(12, 45, 120),
  passing: makeLatencyGroup(8, 30, 85),
  error: makeLatencyGroup(null, null, null),
}

const sampleRun2: RunLatencyData = {
  name: 'Coraza',
  blocked: makeLatencyGroup(10, 40, 100),
  passing: makeLatencyGroup(7, 25, 70),
  error: makeLatencyGroup(null, null, null),
}

// ── T-F88-01 : rendu sans erreur ──────────────────────────────────────────────

describe('T-F88-01 — Rendu sans erreur avec données valides', () => {
  it('rend le composant sans lever d\'exception', () => {
    expect(() => render(<LatencyBarChart runs={[sampleRun]} />)).not.toThrow()
  })
})

// ── T-F88-02 : table sr-only présente ─────────────────────────────────────────

describe('T-F88-02 — data-testid latency-bar-chart-table présent', () => {
  it('la table sr-only est dans le DOM', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    expect(screen.getByTestId('latency-bar-chart-table')).toBeTruthy()
  })
})

// ── T-F88-03 : valeurs P50/P95/P99 correctes ──────────────────────────────────

describe('T-F88-03 — Table sr-only avec les bonnes valeurs', () => {
  it('blocked P50 = 12 ms dans la table', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    const cell = screen.getByTestId('latency-bar-cell-blocked-p50-0')
    expect(cell.textContent).toBe('12 ms')
  })

  it('passing P95 = 30 ms dans la table', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    const cell = screen.getByTestId('latency-bar-cell-passing-p95-0')
    expect(cell.textContent).toBe('30 ms')
  })

  it('error P50 = N/A (null) — jamais "0 ms"', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    const cell = screen.getByTestId('latency-bar-cell-error-p50-0')
    expect(cell.textContent).toBe('N/A')
    expect(cell.textContent).not.toBe('0 ms')
  })
})

// ── T-F88-04 : 2 séries (free-compare) ────────────────────────────────────────

describe('T-F88-04 — 2 séries pour comparaison libre', () => {
  it('les 2 noms de séries sont dans la table', () => {
    render(<LatencyBarChart runs={[sampleRun, sampleRun2]} />)
    const table = screen.getByTestId('latency-bar-chart-table')
    expect(table.textContent).toContain('ModSecurity')
    expect(table.textContent).toContain('Coraza')
  })

  it('blocked P50 série 0 = 12 ms, série 1 = 10 ms', () => {
    render(<LatencyBarChart runs={[sampleRun, sampleRun2]} />)
    expect(screen.getByTestId('latency-bar-cell-blocked-p50-0').textContent).toBe('12 ms')
    expect(screen.getByTestId('latency-bar-cell-blocked-p50-1').textContent).toBe('10 ms')
  })
})

// ── T-F88-05 : bucket entièrement null → N/A N/A N/A ─────────────────────────

describe('T-F88-05 — Bucket tout null → 3 lignes N/A', () => {
  it('error P50/P95/P99 → N/A, N/A, N/A', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    expect(screen.getByTestId('latency-bar-cell-error-p50-0').textContent).toBe('N/A')
    expect(screen.getByTestId('latency-bar-cell-error-p95-0').textContent).toBe('N/A')
    expect(screen.getByTestId('latency-bar-cell-error-p99-0').textContent).toBe('N/A')
  })
})

// ── T-F88-06 : low_sample → warning visible ───────────────────────────────────

describe('T-F88-06 — low_sample → warning affiché', () => {
  it('warning visible quand blocked.low_sample=true', () => {
    const runWithLowSample: RunLatencyData = {
      ...sampleRun,
      blocked: makeLatencyGroup(12, 45, 120, true),
    }
    render(<LatencyBarChart runs={[runWithLowSample]} />)
    expect(screen.getByTestId('latency-bar-chart-low-sample')).toBeTruthy()
  })

  it('pas de warning quand tous les buckets sont low_sample=false', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    expect(screen.queryByTestId('latency-bar-chart-low-sample')).toBeNull()
  })
})

// ── T-F88-07 : titre optionnel ─────────────────────────────────────────────────

describe('T-F88-07 — Titre optionnel rendu si fourni', () => {
  it('titre affiché quand fourni', () => {
    render(<LatencyBarChart runs={[sampleRun]} title="Latences par bucket" />)
    expect(document.body.textContent).toContain('Latences par bucket')
  })

  it('pas de titre si non fourni', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    expect(document.body.textContent).not.toContain('Latences par bucket')
  })
})

// ── T-F88-08 : sans série → rendu vide sans crash ─────────────────────────────

describe('T-F88-08 — Sans série → rendu vide sans crash', () => {
  it('runs=[] → ne rend rien sans exception', () => {
    const { container } = render(<LatencyBarChart runs={[]} />)
    expect(container.firstChild).toBeNull()
  })
})

// ── T-F88-09 : noms de lignes de bucket en français ───────────────────────────

describe('T-F88-09 — Labels Bloquées/Passantes/Erreur présents', () => {
  it('les 3 labels bucket français sont dans la table', () => {
    render(<LatencyBarChart runs={[sampleRun]} />)
    const table = screen.getByTestId('latency-bar-chart-table')
    expect(table.textContent).toContain('Bloquées')
    expect(table.textContent).toContain('Passantes')
    expect(table.textContent).toContain('Erreur')
  })
})
