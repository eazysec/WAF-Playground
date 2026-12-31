// Tests F82/F83 — Couverture d'évaluation + performances WAF (Benchmark)
//
// F82 : P1 (label "Couverture d'évaluation"), P2 (by_matrix contextuel),
//        P3 (unattributed_events dans panneau Inconnus)
// F83 : P5 (note conditionnelle latence bloquée < passante)
//
// Périmètre : composant Benchmark, mode run unique (IS_SIMULATED=false).

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import Benchmark from '@/routes/Benchmark'

// ── Helpers ───────────────────────────────────────────────────────────────────

// Réponse brute de GET /api/runs/{id}/metrics — format API réel (non simulé)
const baseMetrics = {
  run_id: 'run-test-82',
  metrics: {
    detection: {
      recall: { value: 0.92, numerator: 23, denominator: 25, na_reason: null },
      fpr: { value: 0.04, numerator: 2, denominator: 50, na_reason: null },
    },
    prevention: {
      recall: { value: 0.88, numerator: 22, denominator: 25, na_reason: null },
      fpr: { value: 0.02, numerator: 1, denominator: 50, na_reason: null },
    },
    performance: {
      latency_p50_ms_blocked: { value: 12, sample_size: 22, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_blocked: { value: 45, sample_size: 22, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_blocked: { value: 120, sample_size: 22, low_sample: false, percentile_method: 'nearest' },
      latency_p50_ms_passed: { value: 18, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_passed: { value: 55, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_passed: { value: 130, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
      latency_p50_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
    },
  },
  coverage: {
    evaluated: 24,
    eligible: 25,
    by_matrix: {
      detection: { evaluated: 24 },
      prevention: { evaluated: 20 },
    },
    data_completeness: 'complete',
  },
  unknowns: { count: 1, reasons: ['partial_telemetry'] },
  unattributed_events: { no_matching_request: 3 },
  comparability: { status: 'comparable', reasons: [] as string[] },
}

function mockFetch(data: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(data),
      text: () => Promise.resolve(''),
    }),
  )
}

function renderBenchmark(lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <MemoryRouter initialEntries={['/benchmark?run=run-test-82']}>
      <I18nextProvider i18n={i18n}>
        <Benchmark />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── F82 P1 — Section "Couverture d'évaluation" ────────────────────────────────

describe("F82 P1 — Section renommée 'Couverture d'évaluation'", () => {
  it('affiche le titre "Couverture d\'évaluation" (FR)', async () => {
    mockFetch(baseMetrics)
    renderBenchmark('fr')
    await waitFor(() => screen.getByTestId('coverage-section'))
    // Le texte du panel doit contenir "évaluation"
    expect(document.body.textContent).toContain("Couverture d'évaluation")
  })

  it("affiche le sous-libellé 'Scénarios ayant reçu un verdict calculable'", async () => {
    mockFetch(baseMetrics)
    renderBenchmark('fr')
    await waitFor(() => screen.getByTestId('coverage-section'))
    expect(document.body.textContent).toContain('Scénarios ayant reçu un verdict calculable')
  })

  it('affiche "Evaluation coverage" en EN', async () => {
    mockFetch(baseMetrics)
    renderBenchmark('en')
    await waitFor(() => screen.getByTestId('coverage-section'))
    expect(document.body.textContent).toContain('Evaluation coverage')
  })

  it('affiche "24 / 25" dans le compteur de couverture', async () => {
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('coverage-section'))
    const section = screen.getByTestId('coverage-section')
    expect(section.textContent).toContain('24')
    expect(section.textContent).toContain('25')
  })
})

// ── F82 P2 — by_matrix contextuel (détection ≠ prévention) ───────────────────

describe('F82 P2 — by_matrix : affiché si détection ≠ prévention', () => {
  it('affiche le détail by_matrix quand evaluated divergent', async () => {
    // by_matrix.detection.evaluated=24, prevention.evaluated=20 → divergent
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('coverage-by-matrix'))
    const el = screen.getByTestId('coverage-by-matrix')
    expect(el.textContent).toContain('24')
    expect(el.textContent).toContain('20')
  })

  it("n'affiche pas le détail by_matrix quand evaluated sont égaux", async () => {
    mockFetch({
      ...baseMetrics,
      coverage: {
        ...baseMetrics.coverage,
        by_matrix: { detection: { evaluated: 24 }, prevention: { evaluated: 24 } },
      },
    })
    renderBenchmark()
    await waitFor(() => screen.getByTestId('coverage-section'))
    expect(screen.queryByTestId('coverage-by-matrix')).toBeNull()
  })

  it("n'affiche pas le détail by_matrix quand by_matrix est absent", async () => {
    const metricsWithout = {
      ...baseMetrics,
      coverage: { evaluated: 24, eligible: 25, data_completeness: 'complete' },
    }
    mockFetch(metricsWithout)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('coverage-section'))
    expect(screen.queryByTestId('coverage-by-matrix')).toBeNull()
  })
})

// ── F82 P3 — unattributed_events dans panneau Inconnus ───────────────────────

describe('F82 P3 — unattributed_events dans panneau Inconnus', () => {
  it('affiche le comptage des événements WAF non corrélés si > 0', async () => {
    // unattributed_events = { no_matching_request: 3 } → total = 3
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('unattributed-events'))
    const el = screen.getByTestId('unattributed-events')
    expect(el.textContent).toContain('3')
    expect(el.textContent).toContain('no_matching_request')
  })

  it("n'affiche pas le bloc unattributed_events si vide", async () => {
    mockFetch({ ...baseMetrics, unattributed_events: {} })
    renderBenchmark()
    await waitFor(() => screen.getByTestId('unknowns-section'))
    expect(screen.queryByTestId('unattributed-events')).toBeNull()
  })

  it("n'affiche pas le bloc unattributed_events si absent", async () => {
    const metricsWithout = { ...baseMetrics }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    delete (metricsWithout as any).unattributed_events
    mockFetch(metricsWithout)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('unknowns-section'))
    expect(screen.queryByTestId('unattributed-events')).toBeNull()
  })
})

// ── F82 P3 — panneau Inconnus : zéro vs non-zéro ─────────────────────────────

describe('F82 — panneau Inconnus : distinction zéro / non-zéro', () => {
  it('affiche 0 en couleur ok quand unknowns.count = 0', async () => {
    mockFetch({
      ...baseMetrics,
      unknowns: { count: 0, reasons: [] },
      unattributed_events: {},
    })
    renderBenchmark()
    await waitFor(() => screen.getByTestId('unknowns-section'))
    const section = screen.getByTestId('unknowns-section')
    expect(section.textContent?.trim()).toContain('0')
  })

  it('affiche count + raisons quand unknowns.count > 0', async () => {
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('unknowns-section'))
    const section = screen.getByTestId('unknowns-section')
    expect(section.textContent).toContain('1')
    expect(section.textContent).toContain('partial_telemetry')
  })
})

// ── F83 P5 — Note latence bloquée < passante ─────────────────────────────────

describe('F83 P5 — note conditionnelle latence bloquée < passante', () => {
  it('affiche la note quand p50_blocked (12) < p50_passed (18)', async () => {
    // baseMetrics : blocked.p50=12 < passing.p50=18
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('latencies-section'))
    const note = screen.getByTestId('latency-blocked-lower-note')
    expect(note).toBeTruthy()
    expect(note.textContent!.length).toBeGreaterThan(20)
  })

  it("n'affiche pas la note quand p50_blocked >= p50_passed", async () => {
    const metricsHighBlocked = {
      ...baseMetrics,
      metrics: {
        ...baseMetrics.metrics,
        performance: {
          ...baseMetrics.metrics.performance,
          // blocked p50 = 25 > passed p50 = 18 → note absente
          latency_p50_ms_blocked: { value: 25, sample_size: 22, low_sample: false, percentile_method: 'nearest' },
        },
      },
    }
    mockFetch(metricsHighBlocked)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('latencies-section'))
    expect(screen.queryByTestId('latency-blocked-lower-note')).toBeNull()
  })

  it("n'affiche pas la note quand p50_blocked est null", async () => {
    const metricsNullBlocked = {
      ...baseMetrics,
      metrics: {
        ...baseMetrics.metrics,
        performance: {
          ...baseMetrics.metrics.performance,
          latency_p50_ms_blocked: { value: null, sample_size: 0, low_sample: true, percentile_method: 'nearest' },
        },
      },
    }
    mockFetch(metricsNullBlocked)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('latencies-section'))
    expect(screen.queryByTestId('latency-blocked-lower-note')).toBeNull()
  })

  it("n'affiche pas la note quand p50_blocked === p50_passed", async () => {
    const metricsEqual = {
      ...baseMetrics,
      metrics: {
        ...baseMetrics.metrics,
        performance: {
          ...baseMetrics.metrics.performance,
          latency_p50_ms_blocked: { value: 18, sample_size: 22, low_sample: false, percentile_method: 'nearest' },
        },
      },
    }
    mockFetch(metricsEqual)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('latencies-section'))
    expect(screen.queryByTestId('latency-blocked-lower-note')).toBeNull()
  })
})
