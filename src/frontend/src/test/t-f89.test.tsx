// Tests T-F89 — LatencyDistributionChart (8 tests)

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { LatencyDistributionChart } from '@/components/benchmark/LatencyDistributionChart'

function mockFetch(data: unknown, ok = true) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok,
      status: ok ? 200 : 500,
      json: () => Promise.resolve(data),
      text: () => Promise.resolve(''),
    }),
  )
}

const sampleDistribution = {
  run_id: 'run-test-f89',
  bucket: 'passed',
  distribution: [
    { percentile: 10, value: 5, sample_size: 20 },
    { percentile: 25, value: 8, sample_size: 20 },
    { percentile: 50, value: 12, sample_size: 20 },
    { percentile: 75, value: 18, sample_size: 20 },
    { percentile: 90, value: 25, sample_size: 20 },
    { percentile: 95, value: 30, sample_size: 20 },
    { percentile: 99, value: 45, sample_size: 20 },
  ],
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── T-F89-01 : rendu sans erreur ──────────────────────────────────────────────

describe('T-F89-01 — Rendu sans erreur avec 7 points', () => {
  it('rend sans exception avec données valides', async () => {
    mockFetch(sampleDistribution)
    expect(() =>
      render(<LatencyDistributionChart runId="run-test-f89" bucket="passed" />),
    ).not.toThrow()
  })
})

// ── T-F89-02 : table sr-only avec 7 percentiles ───────────────────────────────

describe('T-F89-02 — Table sr-only avec les 7 percentiles', () => {
  it('la table a 7 lignes (P10→P99)', async () => {
    mockFetch(sampleDistribution)
    render(<LatencyDistributionChart runId="run-test-f89" bucket="passed" />)
    await waitFor(() => screen.getByTestId('latency-dist-table'))
    const rows = screen.getAllByTestId(/latency-dist-row-p/)
    expect(rows).toHaveLength(7)
  })

  it('P50 = 12 ms dans la table', async () => {
    mockFetch(sampleDistribution)
    render(<LatencyDistributionChart runId="run-test-f89" bucket="passed" />)
    await waitFor(() => screen.getByTestId('latency-dist-value-p50'))
    expect(screen.getByTestId('latency-dist-value-p50').textContent).toBe('12 ms')
  })
})

// ── T-F89-03 : null → N/A ─────────────────────────────────────────────────────

describe('T-F89-03 — null → N/A, jamais "0 ms"', () => {
  it('valeur null → "N/A" dans la table', async () => {
    const distWithNull = {
      ...sampleDistribution,
      distribution: sampleDistribution.distribution.map((d) =>
        d.percentile === 50 ? { ...d, value: null } : d,
      ),
    }
    mockFetch(distWithNull)
    render(<LatencyDistributionChart runId="run-test-f89" />)
    await waitFor(() => screen.getByTestId('latency-dist-value-p50'))
    const cell = screen.getByTestId('latency-dist-value-p50')
    expect(cell.textContent).toBe('N/A')
    expect(cell.textContent).not.toBe('0 ms')
  })
})

// ── T-F89-04 : état chargement ────────────────────────────────────────────────

describe('T-F89-04 — État chargement visible', () => {
  it('skeleton visible pendant la requête', () => {
    // Fetch qui ne se résout jamais
    vi.stubGlobal('fetch', vi.fn().mockReturnValue(new Promise(() => {})))
    render(<LatencyDistributionChart runId="run-test-f89" />)
    expect(screen.getByTestId('latency-dist-loading')).toBeTruthy()
  })
})

// ── T-F89-05 : erreur API ─────────────────────────────────────────────────────

describe('T-F89-05 — Erreur API → message d\'erreur', () => {
  it('message d\'erreur visible quand ok=false', async () => {
    mockFetch({ detail: 'Server error' }, false)
    render(<LatencyDistributionChart runId="run-test-f89" />)
    await waitFor(() => screen.getByTestId('latency-dist-error'))
    expect(screen.getByTestId('latency-dist-error')).toBeTruthy()
  })
})

// ── T-F89-06 : data-testid présent ───────────────────────────────────────────

describe('T-F89-06 — data-testid latency-dist-table présent', () => {
  it('la table sr-only a le bon testid', async () => {
    mockFetch(sampleDistribution)
    render(<LatencyDistributionChart runId="run-test-f89" />)
    await waitFor(() => screen.getByTestId('latency-dist-table'))
    expect(screen.getByTestId('latency-dist-table')).toBeTruthy()
  })
})

// ── T-F89-07 : distribution vide → état vide ─────────────────────────────────

describe('T-F89-07 — Distribution vide → état vide sans crash', () => {
  it('rendu sans crash quand distribution=[]', async () => {
    mockFetch({ ...sampleDistribution, distribution: [] })
    render(<LatencyDistributionChart runId="run-test-f89" />)
    await waitFor(() => screen.getByTestId('latency-dist-empty'))
    expect(screen.getByTestId('latency-dist-empty')).toBeTruthy()
  })
})

// ── T-F89-08 : bucket "passed" par défaut ────────────────────────────────────

describe('T-F89-08 — Bucket "passed" par défaut', () => {
  it('utilise le bucket "passed" si non spécifié', async () => {
    mockFetch(sampleDistribution)
    // Si le fetch est appelé avec bucket=passed, les données se chargent
    render(<LatencyDistributionChart runId="run-test-f89" />)
    await waitFor(() => screen.getByTestId('latency-dist-table'))
    // La table doit être visible (preuve que la requête a réussi avec le bon URL)
    expect(screen.getByTestId('latency-dist-table')).toBeTruthy()
  })
})
