// Tests T-07-F — Métriques, Benchmark et Reports
// Items couverts : na_reason, latences colonnes distinctes, comparability,
// data_completeness partiel, low_sample, notes 403 et absence événement WAF,
// HTML inline viewer, libellés FR/EN.

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import Benchmark from '@/routes/Benchmark'
import Reports from '@/routes/Reports'

// ── Helpers ───────────────────────────────────────────────────────────────────

// Format brut renvoyé par GET /api/runs/{id}/metrics — utilisé par normalizeMetrics()
const baseMetrics = {
  run_id: 'run-test-01',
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
      latency_p50_ms_passed: { value: 8, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_passed: { value: 30, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_passed: { value: 85, sample_size: 50, low_sample: false, percentile_method: 'nearest' },
      latency_p50_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
    },
  },
  coverage: { evaluated: 24, eligible: 25, data_completeness: 'complete' },
  unknowns: { count: 0, reasons: [] as string[] },
  comparability: { status: 'comparable', reasons: [] as string[] },
}

const baseReports = {
  items: [
    {
      runId: 'run-demo-01',
      dataCompleteness: 'complete',
      htmlUrl: '/api/runs/run-demo-01/reports/html',
      jsonUrl: '/api/runs/run-demo-01/reports/json',
    },
  ],
}

function mockFetch(data: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(data),
      text: () => Promise.resolve(typeof data === 'string' ? data : JSON.stringify(data)),
    }),
  )
}

function mockFetchWithHtmlReport(listData: unknown, htmlContent: string) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      const isHtml = typeof url === 'string' && url.includes('/reports/html')
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(listData),
        text: () => Promise.resolve(isHtml ? htmlContent : ''),
      })
    }),
  )
}

function renderBenchmark(lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <MemoryRouter initialEntries={['/benchmark?run=run-test-01']}>
      <I18nextProvider i18n={i18n}>
        <Benchmark />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

function renderReports(lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <MemoryRouter initialEntries={['/reports']}>
      <I18nextProvider i18n={i18n}>
        <Reports />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── Item : metric_value=null → na_reason affiché, valeur absente ──────────────

describe('T-07-F — metric_value=null : na_reason affiché, valeur absente', () => {
  it('affiche na_reason quand recall_det est null, sans la valeur en pourcentage', async () => {
    mockFetch({
      ...baseMetrics,
      metrics: {
        ...baseMetrics.metrics,
        detection: {
          recall: { value: null, numerator: 0, denominator: 25, na_reason: 'insufficient_data' },
          fpr: baseMetrics.metrics.detection.fpr,
        },
      },
    })
    renderBenchmark()

    // Attend que la matrice soit rendue
    await waitFor(() => screen.getByTestId('detection-matrix'))

    // La valeur numérique est absente
    expect(screen.queryByTestId('recall-det-value')).toBeNull()

    // Le na_reason est présent
    const naEl = screen.getByTestId('recall-det-na')
    expect(naEl.textContent).toContain('insufficient_data')
  })
})

// ── Item : latences dans colonnes distinctes ──────────────────────────────────

describe('T-07-F — latences bloquées / passantes dans colonnes distinctes', () => {
  it('les 3 colonnes de latence sont des éléments DOM distincts', async () => {
    mockFetch(baseMetrics)
    renderBenchmark()

    await waitFor(() => screen.getByTestId('latencies-section'))

    const blocked = screen.getByTestId('latency-blocked')
    const passing = screen.getByTestId('latency-passing')
    const error = screen.getByTestId('latency-error')

    expect(blocked).toBeTruthy()
    expect(passing).toBeTruthy()
    expect(error).toBeTruthy()

    // 3 éléments distincts
    expect(blocked).not.toBe(passing)
    expect(passing).not.toBe(error)
    expect(blocked).not.toBe(error)
  })
})

// ── Item : comparability=not_comparable → mise en garde ──────────────────────

describe('T-07-F — comparability=not_comparable : mise en garde visible', () => {
  it('affiche une mise en garde quand comparability.status = not_comparable', async () => {
    mockFetch({
      ...baseMetrics,
      comparability: { status: 'not_comparable', reasons: ['different_corpus', 'different_adapter_version'] },
    })
    renderBenchmark()

    await waitFor(() => screen.getByTestId('not-comparable-warning'))

    const warning = screen.getByTestId('not-comparable-warning')
    expect(warning.getAttribute('role')).toBe('alert')
    expect(warning.textContent).toContain('different_corpus')
  })

  it("n'affiche pas la mise en garde quand comparability.status = comparable", async () => {
    mockFetch(baseMetrics)
    renderBenchmark()

    await waitFor(() => screen.getByTestId('detection-matrix'))

    expect(screen.queryByTestId('not-comparable-warning')).toBeNull()
  })
})

// ── Item : data_completeness=partial → mention explicite ─────────────────────

describe('T-07-F — data_completeness=partial : mention explicite', () => {
  it('affiche un indicateur distinct quand data_completeness est partial', async () => {
    mockFetch({ ...baseMetrics, coverage: { ...baseMetrics.coverage, data_completeness: 'partial' } })
    renderBenchmark()

    await waitFor(() => screen.getByTestId('data-completeness-partial'))

    const partial = screen.getByTestId('data-completeness-partial')
    expect(partial.textContent!.trim().length).toBeGreaterThan(0)
  })

  it("n'affiche pas l'indicateur partial quand data_completeness est complete", async () => {
    mockFetch(baseMetrics)
    renderBenchmark()

    await waitFor(() => screen.getByTestId('data-completeness-value'))

    expect(screen.queryByTestId('data-completeness-partial')).toBeNull()
  })
})

// ── Item : low_sample=true → flag visible ─────────────────────────────────────

describe('T-07-F — low_sample=true : flag visible dans la colonne concernée', () => {
  it('affiche le flag low_sample dans la colonne erreur uniquement', async () => {
    mockFetch({
      ...baseMetrics,
      metrics: {
        ...baseMetrics.metrics,
        performance: {
          ...baseMetrics.metrics.performance,
          latency_p50_ms_error: { ...baseMetrics.metrics.performance.latency_p50_ms_error, low_sample: true },
          latency_p95_ms_error: { ...baseMetrics.metrics.performance.latency_p95_ms_error, low_sample: true },
          latency_p99_ms_error: { ...baseMetrics.metrics.performance.latency_p99_ms_error, low_sample: true },
        },
      },
    })
    renderBenchmark()

    await waitFor(() => screen.getByTestId('latency-error-low-sample'))

    expect(screen.queryByTestId('latency-blocked-low-sample')).toBeNull()
    expect(screen.queryByTestId('latency-passing-low-sample')).toBeNull()
  })
})

// ── Item : note 403 et note absence événement WAF ─────────────────────────────

describe('T-07-F — notes épistémiques toujours présentes', () => {
  it('affiche la note 403 ≠ blocage WAF prouvé', async () => {
    mockFetch(baseMetrics)
    renderBenchmark()

    await waitFor(() => screen.getByTestId('note-403'))

    expect(screen.getByTestId('note-403').textContent!.length).toBeGreaterThan(0)
  })

  it("affiche la note absence d'événement WAF ≠ absence de détection", async () => {
    mockFetch(baseMetrics)
    renderBenchmark()

    await waitFor(() => screen.getByTestId('note-no-waf-event'))

    expect(screen.getByTestId('note-no-waf-event').textContent!.length).toBeGreaterThan(0)
  })
})

// ── Item : rapport HTML consultable sans quitter l'UI ─────────────────────────

describe("T-07-F — rapport HTML consultable sans quitter l'UI", () => {
  it("affiche un iframe après clic sur le bouton 'Consulter le rapport HTML'", async () => {
    mockFetchWithHtmlReport(baseReports, '<h1>Rapport de démonstration</h1><p>Résultats complets.</p>')
    renderReports()
    const user = userEvent.setup()

    await waitFor(() => screen.getByTestId('report-list'))

    // L'iframe n'est pas encore visible
    expect(screen.queryByTestId('html-viewer-run-demo-01')).toBeNull()

    // Clic sur le bouton
    await user.click(screen.getByTestId('view-html-btn-run-demo-01'))

    // L'iframe apparaît dans la page
    const iframe = await waitFor(() => screen.getByTestId('html-viewer-run-demo-01'))
    expect(iframe.tagName.toLowerCase()).toBe('iframe')
    expect(iframe.getAttribute('srcdoc')).toContain('Rapport de démonstration')
    expect(iframe.getAttribute('sandbox')).toBeTruthy()
  })

  it('masque le viewer après un second clic (toggle)', async () => {
    mockFetchWithHtmlReport(baseReports, '<h1>Rapport de démonstration</h1>')
    renderReports()
    const user = userEvent.setup()

    await waitFor(() => screen.getByTestId('report-list'))

    const btn = screen.getByTestId('view-html-btn-run-demo-01')
    await user.click(btn)
    await waitFor(() => screen.getByTestId('html-viewer-run-demo-01'))
    expect(screen.getByTestId('html-viewer-run-demo-01')).toBeTruthy()

    await user.click(btn)
    expect(screen.queryByTestId('html-viewer-run-demo-01')).toBeNull()
  })
})

// ── Item : complétude partielle dans les rapports ─────────────────────────────

describe('T-07-F — rapport partiel : mention visible dans la liste', () => {
  it('affiche la mention partielle pour un run à complétude partielle', async () => {
    mockFetch({
      items: [
        {
          runId: 'run-partial-01',
          dataCompleteness: 'partial',
          htmlUrl: '/api/runs/run-partial-01/reports/html',
          jsonUrl: '/api/runs/run-partial-01/reports/json',
        },
        {
          runId: 'run-demo-01',
          dataCompleteness: 'complete',
          htmlUrl: '/api/runs/run-demo-01/reports/html',
          jsonUrl: '/api/runs/run-demo-01/reports/json',
        },
      ],
    })
    renderReports()

    await waitFor(() => screen.getByTestId('partial-completeness-run-partial-01'))

    expect(screen.queryByTestId('partial-completeness-run-demo-01')).toBeNull()
  })
})

// ── Item : G33 — MetricRow wrapper testid ─────────────────────────────────────

describe('T-09-D — G33 : MetricRow wrapper data-testid présent (6 cas)', () => {
  it('cas 1 — ligne recall-det existe dans le DOM', async () => {
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('detection-matrix'))
    expect(screen.getByTestId('recall-det')).toBeTruthy()
  })

  it('cas 2 — recall-det-value présent quand valeur numérique disponible', async () => {
    mockFetch(baseMetrics)
    renderBenchmark()
    await waitFor(() => screen.getByTestId('recall-det'))
    expect(screen.getByTestId('recall-det-value')).toBeTruthy()
    expect(screen.queryByTestId('recall-det-na')).toBeNull()
  })

  it('cas 3 — recall-det-na présent quand valeur est null', async () => {
    mockFetch({
      ...baseMetrics,
      metrics: {
        ...baseMetrics.metrics,
        detection: {
          recall: { value: null, numerator: 0, denominator: 0, na_reason: 'no_data' },
          fpr: baseMetrics.metrics.detection.fpr,
        },
      },
    })
    renderBenchmark()
    await waitFor(() => screen.getByTestId('recall-det'))
    expect(screen.getByTestId('recall-det-na')).toBeTruthy()
    expect(screen.queryByTestId('recall-det-value')).toBeNull()
  })

  it('cas 4 — recall-det-value présent quand data_completeness=partial', async () => {
    mockFetch({ ...baseMetrics, coverage: { ...baseMetrics.coverage, data_completeness: 'partial' } })
    renderBenchmark()
    await waitFor(() => screen.getByTestId('recall-det'))
    // La ligne est toujours présente ; la valeur dépend des données, pas de la complétude
    expect(screen.getByTestId('recall-det-value')).toBeTruthy()
  })

  it('cas 5 — recall-det-value présent quand data_completeness=unknown', async () => {
    mockFetch({ ...baseMetrics, coverage: { ...baseMetrics.coverage, data_completeness: 'unknown' } })
    renderBenchmark()
    await waitFor(() => screen.getByTestId('recall-det'))
    expect(screen.getByTestId('recall-det-value')).toBeTruthy()
  })

  it('cas 6 — recall-det absent si aucune donnée de run (état chargement)', async () => {
    // Sans mock fetch → le composant affiche l'état de chargement, pas de matrice
    renderBenchmark()
    // La matrice n'est pas encore rendue → recall-det absent
    expect(screen.queryByTestId('recall-det')).toBeNull()
  })
})

// ── Item : libellés FR/EN corrects ────────────────────────────────────────────

describe('T-07-F — libellés FR/EN métriques', () => {
  it('les libellés de matrices et notes sont distincts en FR et EN', () => {
    // Vérification directe des clés i18n — pas besoin de rendu
    expect(i18n.t('metrics.detection_matrix', { lng: 'fr', ns: 'ui' })).toBe('Matrice de détection')
    expect(i18n.t('metrics.detection_matrix', { lng: 'en', ns: 'ui' })).toBe('Detection matrix')
    expect(i18n.t('metrics.recall_det', { lng: 'fr', ns: 'domains' })).toBe('Rappel (détection)')
    expect(i18n.t('metrics.recall_det', { lng: 'en', ns: 'domains' })).toBe('Recall (detection)')
    expect(i18n.t('metrics.403_not_proof', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('metrics.403_not_proof', { lng: 'en', ns: 'ui' }),
    )
    expect(i18n.t('metrics.no_waf_event_not_proof', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('metrics.no_waf_event_not_proof', { lng: 'en', ns: 'ui' }),
    )
    expect(i18n.t('metrics.low_sample_warning', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('metrics.low_sample_warning', { lng: 'en', ns: 'ui' }),
    )
  })

  it('les libellés de rapports sont différents en FR et EN', () => {
    expect(i18n.t('reports.title', { lng: 'fr', ns: 'ui' })).toBe('Rapports')
    expect(i18n.t('reports.title', { lng: 'en', ns: 'ui' })).toBe('Reports')
    expect(i18n.t('reports.view_html', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('reports.view_html', { lng: 'en', ns: 'ui' }),
    )
  })
})
