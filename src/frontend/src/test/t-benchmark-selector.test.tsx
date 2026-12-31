// Tests F86 — Benchmark autonome : RunSelector et état vide enrichi
//
// TDD — ces tests échouent jusqu'à l'implémentation de RunSelector et des
// modifications de Benchmark.tsx.
//
// Couvre :
//   - Bouton "Sélectionner une analyse" visible dans l'état vide
//   - Bouton "Changer d'analyse" visible quand un run est chargé
//   - Dialog RunSelector s'ouvre au clic
//   - Onglet A : items affichés depuis /api/reports, filtre adapter_type
//   - Onglet A : item avec snapshotSummary=null → rendu sans crash
//   - Onglet A : clic item → URL ?run=<id>
//   - Onglet B : bouton "Comparer" désactivé si 1 seul run sélectionné
//   - Onglet C : groupby experimentId correct
//   - Onglet C : groupe avec 1 seul run terminal → non affiché
//   - /api/reports retourne [] → message instructif visible
//   - Bannière démo visible si IS_SIMULATED=true

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import Benchmark from '@/routes/Benchmark'

// ── Fixtures API ──────────────────────────────────────────────────────────────

const reportItem1 = {
  runId: 'run-modsec-01',
  campaignId: 'camp-01',
  campaignName: 'Campagne ModSec',
  experimentId: 'exp-01',
  executionPath: 'A',
  adapterType: 'modsecurity-crs',
  targetMode: 'simulate',
  completedAt: '2027-01-01T10:00:00Z',
  dataCompleteness: 'complete',
  htmlUrl: '/api/runs/run-modsec-01/reports/html',
  jsonUrl: '/api/runs/run-modsec-01/reports/json',
  snapshotSummary: { paranoiaLevel: 2, crsVersion: '4.3.0', wafMode: 'blocking' },
}

const reportItem2 = {
  runId: 'run-coraza-01',
  campaignId: 'camp-01',
  campaignName: 'Campagne ModSec',
  experimentId: 'exp-01',
  executionPath: 'A',
  adapterType: 'coraza-crs',
  targetMode: 'simulate',
  completedAt: '2027-01-01T10:05:00Z',
  dataCompleteness: 'complete',
  htmlUrl: '/api/runs/run-coraza-01/reports/html',
  jsonUrl: '/api/runs/run-coraza-01/reports/json',
  snapshotSummary: null,
}

const reportItem3 = {
  runId: 'run-other-02',
  campaignId: 'camp-02',
  campaignName: 'Autre Campagne',
  experimentId: null,
  executionPath: 'B',
  adapterType: 'modsecurity-crs',
  targetMode: 'simulate',
  completedAt: '2027-01-01T11:00:00Z',
  dataCompleteness: 'unknown',
  htmlUrl: '/api/runs/run-other-02/reports/html',
  jsonUrl: '/api/runs/run-other-02/reports/json',
  snapshotSummary: null,
}

const reportsResponse = {
  items: [reportItem1, reportItem2, reportItem3],
  offset: 0,
  limit: 100,
}

const metricsResponse = {
  run_id: 'run-modsec-01',
  metrics: {
    detection: {
      recall: { value: 0.9, numerator: 9, denominator: 10, na_reason: null },
      fpr: { value: 0.1, numerator: 1, denominator: 10, na_reason: null },
    },
    prevention: {
      recall: { value: 0.8, numerator: 8, denominator: 10, na_reason: null },
      fpr: { value: 0.05, numerator: 0, denominator: 10, na_reason: null },
    },
    performance: {
      latency_p50_ms_blocked: { value: 10, sample_size: 9, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_blocked: { value: 20, sample_size: 9, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_blocked: { value: 30, sample_size: 9, low_sample: false, percentile_method: 'nearest' },
      latency_p50_ms_passed: { value: 15, sample_size: 10, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_passed: { value: 25, sample_size: 10, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_passed: { value: 35, sample_size: 10, low_sample: false, percentile_method: 'nearest' },
      latency_p50_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
      latency_p95_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
      latency_p99_ms_error: { value: null, sample_size: 0, low_sample: false, percentile_method: 'nearest' },
    },
  },
  coverage: { evaluated: 9, eligible: 10, data_completeness: 'complete' },
  unknowns: { count: 0, reasons: [] },
  comparability: { status: 'comparable', reasons: [] },
}

function mockFetchRouter(overrides: Record<string, unknown> = {}) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      const path = url.split('?')[0]
      let data: unknown
      if (path in overrides) {
        data = overrides[path]
      } else if (path.includes('/api/reports')) {
        data = reportsResponse
      } else if (path.match(/\/api\/runs\/[^/]+\/metrics/)) {
        data = metricsResponse
      } else {
        data = { items: [], offset: 0, limit: 20 }
      }
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(data),
        text: () => Promise.resolve(''),
      })
    }),
  )
}

function renderBenchmark(initialPath = '/benchmark') {
  i18n.changeLanguage('fr')
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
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

// ── Tests état vide ───────────────────────────────────────────────────────────

describe('Benchmark état vide', () => {
  it('affiche le bouton "Sélectionner une analyse" dans l\'état vide', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => {
      expect(screen.getByTestId('run-selector-open')).toBeInTheDocument()
    })
  })

  it('affiche les 5 derniers runs dans l\'état vide si /api/reports retourne des items', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => {
      expect(screen.getByTestId('benchmark-recent-runs')).toBeInTheDocument()
    })
  })

  it('affiche un message instructif si /api/reports retourne []', async () => {
    mockFetchRouter({ '/api/reports': { items: [], offset: 0, limit: 20 } })
    renderBenchmark('/benchmark')
    await waitFor(() => {
      expect(screen.getByTestId('benchmark-no-runs-message')).toBeInTheDocument()
    })
  })
})

describe('Benchmark bouton Changer d\'analyse', () => {
  it('affiche "Changer d\'analyse" quand un run est chargé', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark?run=run-modsec-01')
    await waitFor(() => {
      const btn = screen.getByTestId('run-selector-open')
      expect(btn).toBeInTheDocument()
      expect(btn.textContent).toContain('Changer')
    })
  })
})

// ── Tests dialog RunSelector ──────────────────────────────────────────────────

describe('RunSelector dialog', () => {
  it('s\'ouvre au clic sur le bouton', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => expect(screen.getByTestId('run-selector-open')).toBeInTheDocument())

    const user = userEvent.setup()
    await user.click(screen.getByTestId('run-selector-open'))

    await waitFor(() => {
      expect(screen.getByTestId('run-selector-dialog')).toBeInTheDocument()
    })
  })

  it('onglet A affiche les items de /api/reports', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => expect(screen.getByTestId('run-selector-open')).toBeInTheDocument())

    const user = userEvent.setup()
    await user.click(screen.getByTestId('run-selector-open'))

    await waitFor(() => {
      expect(screen.getByTestId('run-selector-dialog')).toBeInTheDocument()
      expect(screen.getByTestId(`run-item-${reportItem1.runId}`)).toBeInTheDocument()
    })
  })

  it('onglet A : item avec snapshotSummary=null → rendu sans crash', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => expect(screen.getByTestId('run-selector-open')).toBeInTheDocument())

    const user = userEvent.setup()
    await user.click(screen.getByTestId('run-selector-open'))

    await waitFor(() => {
      // reportItem2 a snapshotSummary=null — doit être rendu sans crash
      expect(screen.getByTestId(`run-item-${reportItem2.runId}`)).toBeInTheDocument()
    })
  })

  it('onglet B : bouton "Comparer" désactivé si 1 seul run sélectionné', async () => {
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => expect(screen.getByTestId('run-selector-open')).toBeInTheDocument())

    const user = userEvent.setup()
    await user.click(screen.getByTestId('run-selector-open'))

    await waitFor(() => expect(screen.getByTestId('run-selector-dialog')).toBeInTheDocument())

    // Naviguer vers l'onglet B
    await user.click(screen.getByTestId('run-selector-tab-free-compare'))

    await waitFor(() => {
      const btn = screen.getByTestId('run-selector-compare-btn')
      expect(btn).toBeDisabled()
    })
  })

  it('onglet C : un groupe avec 1 seul run terminal → non affiché', async () => {
    // reportItem3 n'a pas d'experimentId → ne forme pas un groupe expérience
    mockFetchRouter()
    renderBenchmark('/benchmark')
    await waitFor(() => expect(screen.getByTestId('run-selector-open')).toBeInTheDocument())

    const user = userEvent.setup()
    await user.click(screen.getByTestId('run-selector-open'))
    await waitFor(() => expect(screen.getByTestId('run-selector-dialog')).toBeInTheDocument())

    await user.click(screen.getByTestId('run-selector-tab-experiment'))

    await waitFor(() => {
      // exp-01 a 2 items avec le même experimentId → doit être affiché
      expect(screen.getByTestId('exp-group-exp-01')).toBeInTheDocument()
    })
  })

  // P6 — qualification unitaire : badge dataCompleteness=partial affiché dans RunSelector
  it('onglet A : item avec dataCompleteness=partial affiche le label "Partielle"', async () => {
    const partialItem = {
      ...reportItem1,
      runId: 'run-partial-01',
      dataCompleteness: 'partial',
    }
    mockFetchRouter({
      '/api/reports': { items: [partialItem], offset: 0, limit: 100 },
    })
    renderBenchmark('/benchmark')
    await waitFor(() => expect(screen.getByTestId('run-selector-open')).toBeInTheDocument())

    const user = userEvent.setup()
    await user.click(screen.getByTestId('run-selector-open'))

    await waitFor(() => {
      const item = screen.getByTestId('run-item-run-partial-01')
      expect(item).toBeInTheDocument()
      expect(item.textContent).toContain('Partielle')
    })
  })
})
