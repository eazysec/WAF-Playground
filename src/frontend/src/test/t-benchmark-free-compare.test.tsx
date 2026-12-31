// Tests F86 — Benchmark autonome : mode comparaison libre (?run_a=...&run_b=...)
//
// TDD — ces tests échouent jusqu'à l'implémentation dans Benchmark.tsx.
//
// Couvre :
//   - ?run_a=A&run_b=B : appel /api/runs/A/compare/B
//   - Latences P50/P95/P99 bloquées/passantes affichées ("Latences comparées")
//   - Mention "Surcoût WAF" absente si aucun run n'a execution_path=C (test négatif)
//   - Mention "Surcoût WAF" présente si l'un a execution_path=C (test positif) [cas requis F83]
//   - comparability=not_comparable → mise en garde visible
//   - study_variable_differences affiché
//   - dataCompleteness.runA=partial → mention visible
//   - Erreur 404 → message d'erreur orientant
//   - Erreur 409 → message d'erreur orientant
//   - Bannière démo visible si IS_SIMULATED=true (non testé ici — dépend de la variable build)

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import Benchmark from '@/routes/Benchmark'

// ── Fixtures API ──────────────────────────────────────────────────────────────

// Réponse brute de GET /api/runs/A/compare/B — format API réel (camelCase)
const compareResponseBase = {
  runA: { id: 'run-a', startedAt: null, completedAt: '2027-01-01T10:00:00Z', configSnapshotId: null, executionPath: 'A' },
  runB: { id: 'run-b', startedAt: null, completedAt: '2027-01-01T10:30:00Z', configSnapshotId: null, executionPath: 'A' },
  configDiff: {},
  comparability: 'comparable',
  comparabilityReasons: [],
  studyVariableDifferences: { adapter_type: { a: 'modsecurity-crs', b: 'coraza-crs' } },
  effectiveScope: {
    scenarioIdsA: ['WAF-SQLI-001'],
    scenarioIdsB: ['WAF-SQLI-001'],
    commonScenarioIds: ['WAF-SQLI-001'],
    isPartialA: false,
    isPartialB: false,
    nonPairableExecutions: 0,
    proofReferences: [],
  },
  metrics: {
    detection: {
      ratios: {
        recallDet: { a: 0.9, b: 0.8, naReasonA: null, naReasonB: null },
        fprDet: { a: 0.1, b: 0.2, naReasonA: null, naReasonB: null },
      },
    },
    prevention: {
      ratios: {
        recallPrev: { a: 0.8, b: 0.7, naReasonA: null, naReasonB: null },
        fprPrev: { a: 0.05, b: 0.1, naReasonA: null, naReasonB: null },
      },
    },
    latency: {
      blockedP50Ms: { a: 10, b: 12, naReasonA: null, naReasonB: null },
      blockedP95Ms: { a: 25, b: 28, naReasonA: null, naReasonB: null },
      blockedP99Ms: { a: 50, b: 55, naReasonA: null, naReasonB: null },
      passedP50Ms: { a: 15, b: 18, naReasonA: null, naReasonB: null },
      passedP95Ms: { a: 30, b: 35, naReasonA: null, naReasonB: null },
      passedP99Ms: { a: 60, b: 65, naReasonA: null, naReasonB: null },
    },
  },
  dataCompleteness: { runA: 'complete', runB: 'complete' },
}

const reportsResponse = {
  items: [],
  offset: 0,
  limit: 5,
}

function mockFetch(compareResponse: unknown = compareResponseBase, status = 200) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      const path = url.split('?')[0]
      if (path.includes('/api/runs/') && path.includes('/compare/')) {
        if (status === 404) {
          return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'Run introuvable' }), text: () => Promise.resolve('') })
        }
        if (status === 409) {
          return Promise.resolve({ ok: false, status: 409, json: () => Promise.resolve({ detail: 'Run non terminé' }), text: () => Promise.resolve('') })
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve(compareResponse), text: () => Promise.resolve('') })
      }
      // /api/reports → liste vide pour simplifier
      return Promise.resolve({ ok: true, json: () => Promise.resolve(reportsResponse), text: () => Promise.resolve('') })
    }),
  )
}

function renderBenchmark(initialPath = '/benchmark?run_a=run-a&run_b=run-b') {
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

// ── Tests mode comparaison libre ──────────────────────────────────────────────

describe('Benchmark mode comparaison libre (?run_a=&run_b=)', () => {
  it('appelle /api/runs/run-a/compare/run-b et affiche les résultats', async () => {
    mockFetch()
    renderBenchmark()
    await waitFor(() => {
      // Le tableau de comparaison doit apparaître
      expect(screen.getByTestId('free-compare-view')).toBeInTheDocument()
    })
  })

  it('affiche une section de latences avec libellé "Latences comparées"', async () => {
    mockFetch()
    renderBenchmark()
    await waitFor(() => {
      expect(screen.getByTestId('free-compare-latencies')).toBeInTheDocument()
    })
    // Le libellé doit contenir "Latences comparées" ou équivalent i18n
    const section = screen.getByTestId('free-compare-latencies')
    expect(section.textContent).toMatch(/latence/i)
  })

  it('[test négatif] pas de mention "Surcoût WAF" si aucun run n\'a execution_path=C', async () => {
    // runA et runB ont executionPath=A → pas d'overhead
    mockFetch()
    renderBenchmark()
    await waitFor(() => expect(screen.getByTestId('free-compare-view')).toBeInTheDocument())

    // La mention "surcoût" ne doit pas apparaître
    expect(screen.queryByTestId('free-compare-overhead-note')).not.toBeInTheDocument()
  })

  it('[test positif] mention "Surcoût WAF" présente si run_b a execution_path=C', async () => {
    const compareWithC = {
      ...compareResponseBase,
      runB: { ...compareResponseBase.runB, executionPath: 'C' },
    }
    mockFetch(compareWithC)
    renderBenchmark()
    await waitFor(() => expect(screen.getByTestId('free-compare-view')).toBeInTheDocument())
    await waitFor(() => {
      expect(screen.getByTestId('free-compare-overhead-note')).toBeInTheDocument()
    })
  })

  it('affiche une mise en garde si comparability=not_comparable', async () => {
    const notComparable = {
      ...compareResponseBase,
      comparability: 'not_comparable',
      comparabilityReasons: ['different_target_mode'],
    }
    mockFetch(notComparable)
    renderBenchmark()
    await waitFor(() => {
      expect(screen.getByTestId('not-comparable-warning')).toBeInTheDocument()
    })
  })

  it('affiche study_variable_differences si présent', async () => {
    mockFetch()
    renderBenchmark()
    await waitFor(() => {
      // Les différences de variables d'étude (adapter_type) doivent être affichées
      expect(screen.getByTestId('study-variable-differences')).toBeInTheDocument()
    })
  })

  it('affiche mention incomplétude si dataCompleteness.runA=partial', async () => {
    const partialA = {
      ...compareResponseBase,
      dataCompleteness: { runA: 'partial', runB: 'complete' },
    }
    mockFetch(partialA)
    renderBenchmark()
    await waitFor(() => {
      expect(screen.getByTestId('free-compare-completeness-warning')).toBeInTheDocument()
    })
  })

  it('affiche message erreur orientant pour erreur 404 (run inexistant)', async () => {
    mockFetch(null, 404)
    renderBenchmark()
    await waitFor(() => {
      const alert = screen.getByRole('alert')
      expect(alert).toBeInTheDocument()
    })
  })

  it('affiche message erreur orientant pour erreur 409 (run non terminal)', async () => {
    mockFetch(null, 409)
    renderBenchmark()
    await waitFor(() => {
      const alert = screen.getByRole('alert')
      expect(alert).toBeInTheDocument()
    })
  })
})
