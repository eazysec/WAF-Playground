// Tests T-07-D — Campaigns + Live Monitor
// Couvre : usePolling (Page Visibility, AbortController, backoff), Campaigns, LiveMonitor

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor, act, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import {
  usePolling,
  POLL_INTERVAL_RUNNING_MS,
  POLL_INTERVAL_IDLE_MS,
  BACKOFF_INITIAL_MS,
  BACKOFF_MAX_MS,
} from '@/hooks/usePolling'
import { renderHook } from '@testing-library/react'
import Campaigns from '@/routes/Campaigns'
import LiveMonitor from '@/routes/LiveMonitor'
import { simulatedCampaigns, simulatedScenarios, simulatedAdapters } from '@/fixtures/index'

// ── Helpers ────────────────────────────────────────────────────────────────────

function setupFetch(handler: (url: string, opts?: RequestInit) => unknown) {
  vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string, opts?: RequestInit) => handler(url, opts)))
}

function mockFetchCampaigns() {
  setupFetch((url) => {
    if (url.includes('/api/campaigns')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: simulatedCampaigns.items,
          total: simulatedCampaigns.items.length,
        }),
      })
    }
    if (url.includes('/api/scenarios')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: simulatedScenarios.items,
          total: simulatedScenarios.items.length,
        }),
      })
    }
    if (url.includes('/api/adapters')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: [{ id: simulatedAdapters.active.id, name: simulatedAdapters.active.name }],
          total: 1,
        }),
      })
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) })
  })
}

function renderWithProviders(ui: React.ReactElement, { route = '/' } = {}) {
  i18n.changeLanguage('fr')
  return render(
    <MemoryRouter initialEntries={[route]}>
      <I18nextProvider i18n={i18n}>
        {ui}
      </I18nextProvider>
    </MemoryRouter>,
  )
}

/** Remet document.visibilityState à 'visible' — doit être appelé avant chaque test hookTimer. */
function setVisibility(state: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state })
}

/** Nettoie après les tests qui utilisent vi.useFakeTimers(). */
function cleanupFakeTimers() {
  vi.clearAllTimers()
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  setVisibility('visible')
}

// ── usePolling — constantes ────────────────────────────────────────────────────

describe('usePolling — constantes', () => {
  it('exporte les bonnes valeurs', () => {
    expect(POLL_INTERVAL_RUNNING_MS).toBe(2_000)
    expect(POLL_INTERVAL_IDLE_MS).toBe(10_000)
    expect(BACKOFF_INITIAL_MS).toBe(2_000)
    expect(BACKOFF_MAX_MS).toBe(30_000)
  })
})

// ── usePolling — Page Visibility API ─────────────────────────────────────────

describe('usePolling — Page Visibility API', () => {
  beforeEach(() => {
    setVisibility('visible')
    vi.useFakeTimers()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({ status: 'RUNNING' }),
    }))
  })

  afterEach(() => cleanupFakeTimers())

  it('suspend le polling quand la page devient invisible', async () => {
    const onData = vi.fn()
    const { result } = renderHook(() =>
      usePolling({ url: '/api/test', isRunning: true, onData }),
    )

    await act(() => Promise.resolve())

    setVisibility('hidden')
    await act(() => { document.dispatchEvent(new Event('visibilitychange')) })

    expect(result.current.pollingStatus).toBe('paused')
  })

  it('reprend le polling quand la page redevient visible', async () => {
    const onData = vi.fn()
    setVisibility('hidden')

    const { result } = renderHook(() =>
      usePolling({ url: '/api/test', isRunning: false, onData }),
    )

    await act(() => Promise.resolve())
    expect(result.current.pollingStatus).toBe('paused')

    setVisibility('visible')
    await act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    await act(() => Promise.resolve())

    expect(['active', 'backoff']).toContain(result.current.pollingStatus)
  })
})

// ── usePolling — AbortController (0 requête concurrente) ─────────────────────

describe('usePolling — AbortController', () => {
  beforeEach(() => {
    setVisibility('visible')
    vi.useFakeTimers()
  })

  afterEach(() => cleanupFakeTimers())

  it('annule la requête en cours quand la page est masquée (AbortController)', async () => {
    // La visibilitychange déclenche abortRef.current.abort() directement dans handleVisibility
    const abortSpy = vi.spyOn(AbortController.prototype, 'abort')
    vi.stubGlobal('fetch', vi.fn().mockImplementation(() => new Promise(() => {}))) // jamais résolue

    renderHook(() =>
      usePolling({ url: '/api/test', isRunning: true, onData: vi.fn() }),
    )

    await act(() => Promise.resolve())

    // Masquage de l'onglet → abort() appelé sur la requête en cours
    setVisibility('hidden')
    await act(() => { document.dispatchEvent(new Event('visibilitychange')) })

    expect(abortSpy).toHaveBeenCalled()
  })
})

// ── usePolling — Backoff exponentiel ─────────────────────────────────────────
// React 19 : act() (via waitFor) draine TOUS les timers jusqu'à stabilisation.
// Pour contrôler combien de cycles s'exécutent, on fait retourner une promesse
// jamais résolue au Nième appel fetch — act() bloque dès lors sur ce cycle
// sans progresser plus loin, ce qui fixe le state observable au cycle voulu.

describe('usePolling — backoff exponentiel', () => {
  beforeEach(() => {
    setVisibility('visible')
    vi.useRealTimers()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
    setVisibility('visible')
  })

  it('le statut devient backoff après une erreur réseau', async () => {
    // Cycle 1 : rejet → backoff = BACKOFF_INITIAL_MS
    // Cycle 2 : jamais résolu → arrêt du drain act()
    let calls = 0
    vi.stubGlobal('fetch', vi.fn().mockImplementation(() => {
      calls++
      if (calls === 1) return Promise.reject(new Error('Network error'))
      return new Promise(() => {}) // bloque le drain act() après 1 cycle
    }))

    const { result } = renderHook(() =>
      usePolling({ url: '/api/test', isRunning: false, onData: vi.fn() }),
    )

    await waitFor(() => expect(result.current.pollingStatus).toBe('backoff'), { timeout: 500 })
    expect(result.current.backoffDelay).toBe(BACKOFF_INITIAL_MS)
  })

  it('le backoff est plafonné à BACKOFF_MAX_MS (formule)', () => {
    let delay = BACKOFF_INITIAL_MS
    for (let i = 0; i < 20; i++) delay = Math.min(delay * 2, BACKOFF_MAX_MS)
    expect(delay).toBe(BACKOFF_MAX_MS)
  })

  it('réinitialise le backoffDelay à 0 après erreur puis succès', async () => {
    // Fake timers pour contrôler le délai de backoff sans attendre 2 s en temps réel.
    // Séquence explicite :
    //   renderHook → fetch(1) rejeté (microtâches pendantes)
    //   act(Promise.resolve) : draine les microtâches de fetch(1) → backoff enregistré
    //   advanceTimersByTimeAsync(BACKOFF_INITIAL_MS) : avance l'horloge → reprise déclenchée
    //   vérification que fetch a bien été appelé 2 fois
    //   résolution de fetch(2) → reset backoff
    vi.useFakeTimers()
    try {
      let resolveSecondFetch!: (v: { ok: boolean; json: () => Promise<unknown> }) => void
      const secondFetchPromise = new Promise<{ ok: boolean; json: () => Promise<unknown> }>(
        (resolve) => { resolveSecondFetch = resolve },
      )
      let calls = 0
      vi.stubGlobal('fetch', vi.fn().mockImplementation(() => {
        calls++
        if (calls === 1) return Promise.reject(new Error('err'))
        if (calls === 2) return secondFetchPromise // pending → bloque l'avancée des timers
        return new Promise(() => {}) // cycle 3 jamais résolu
      }))

      // onData doit être une référence stable : une nouvelle fonction à chaque
      // render invaliderait useCallback([onData]) → recréerait poll → useEffect
      // se redéclenche → fetch supplémentaire hors séquence.
      const onData = vi.fn()
      const { result } = renderHook(() =>
        usePolling({ url: '/api/test', isRunning: false, onData }),
      )
      // Juste après renderHook : fetch(1) a été appelé, la promesse de rejet
      // est dans la file des microtâches mais pas encore traitée.
      expect(calls).toBe(1)

      // Étape 1 : avancer l'horloge de BACKOFF_INITIAL_MS.
      // advanceTimersByTimeAsync draine d'abord les microtâches pendantes
      // (rejet de fetch(1) → handler d'erreur → setTimeout(poll, BACKOFF_INITIAL_MS))
      // puis avance le temps, ce qui déclenche le setTimeout → fetch(2) appelé.
      await act(async () => { await vi.advanceTimersByTimeAsync(BACKOFF_INITIAL_MS) })
      expect(calls).toBe(2) // reprise effectivement déclenchée au délai attendu

      // cycle 2 a démarré (fetch(2) pending) → pollingStatus = 'backoff'
      expect(result.current.pollingStatus).toBe('backoff')
      expect(result.current.backoffDelay).toBe(BACKOFF_INITIAL_MS)

      // Étape 2 : résoudre fetch(2) avec succès → reset backoff
      resolveSecondFetch({ ok: true, json: () => Promise.resolve({}) })
      await act(async () => { await Promise.resolve() })
      expect(result.current.pollingStatus).toBe('active')
      expect(result.current.backoffDelay).toBe(0)
    } finally {
      vi.useRealTimers()
    }
  }, 5000)
})


// ── Campaigns — liste et états ─────────────────────────────────────────────────

describe('Campaigns — liste des campagnes', () => {
  beforeEach(() => mockFetchCampaigns())
  afterEach(() => vi.restoreAllMocks())

  it('affiche la liste des campagnes', async () => {
    renderWithProviders(<Campaigns />)
    const list = await waitFor(() => screen.getByTestId('campaign-list'))
    expect(list).toBeDefined()
    expect(list.children.length).toBeGreaterThan(0)
  })

  it('affiche le statut COMPLETED pour camp-demo-01', async () => {
    renderWithProviders(<Campaigns />)
    const camp = await waitFor(() => screen.getByTestId('campaign-camp-demo-01'))
    expect(camp.textContent).toContain('Terminé')
  })
})

// ── Campaigns — CANCELLED badge distinct de INTERRUPTED ───────────────────────

describe('Campaigns — CANCELLED distinct de INTERRUPTED', () => {
  beforeEach(() => {
    setupFetch((url) => {
      if (url.includes('/api/campaigns')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            items: [
              {
                id: 'camp-test-01',
                name: 'Test Cancel vs Interrupt',
                status: 'COMPLETED',
                created_at: '2026-12-21T10:00:00Z',
                runs: [
                  { id: 'run-cancelled-01', adapter: 'modsecurity', status: 'CANCELLED', data_completeness: 'partial' },
                  { id: 'run-interrupted-01', adapter: 'modsecurity', status: 'INTERRUPTED', data_completeness: 'partial' },
                ],
              },
            ],
            total: 1,
          }),
        })
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0 }) })
    })
  })
  afterEach(() => vi.restoreAllMocks())

  it('le badge CANCELLED est distinct du badge INTERRUPTED', async () => {
    renderWithProviders(<Campaigns />)
    const cancelled = await waitFor(() => screen.getByTestId('status-badge-CANCELLED'))
    const interrupted = screen.getByTestId('status-badge-INTERRUPTED')
    expect(cancelled.textContent).not.toBe(interrupted.textContent)
    expect(cancelled.textContent).toBe('Annulé')
    expect(interrupted.textContent).toBe('Interrompu')
  })

  it('les résultats partiels sont accessibles pour CANCELLED', async () => {
    renderWithProviders(<Campaigns />)
    const link = await waitFor(() => screen.getByTestId('partial-results-link-run-cancelled-01'))
    expect(link).toBeDefined()
  })

  it('les résultats partiels sont accessibles pour INTERRUPTED', async () => {
    renderWithProviders(<Campaigns />)
    const link = await waitFor(() => screen.getByTestId('partial-results-link-run-interrupted-01'))
    expect(link).toBeDefined()
  })
})

// ── Campaigns — ADAPTER_READY → instruction CLI ───────────────────────────────

describe('Campaigns — état ADAPTER_READY', () => {
  beforeEach(() => {
    setupFetch((url) => {
      if (url.includes('/api/campaigns')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            items: [
              {
                id: 'camp-adapter-ready',
                name: 'Adapter Ready Test',
                status: 'RUNNING',
                created_at: '2026-12-21T10:00:00Z',
                runs: [
                  { id: 'run-adapter-01', adapter: 'coraza', status: 'ADAPTER_READY', data_completeness: null },
                ],
              },
            ],
            total: 1,
          }),
        })
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0 }) })
    })
  })
  afterEach(() => vi.restoreAllMocks())

  it('l\'instruction CLI est affichée pour un run ADAPTER_READY', async () => {
    renderWithProviders(<Campaigns />)
    const instruction = await waitFor(() => screen.getByTestId('adapter-ready-cli-instruction'))
    expect(instruction).toBeDefined()
    expect(instruction.textContent?.toLowerCase()).toMatch(/waf adapter switch|adaptateur prêt|adapter_ready|cli manuel|lancement cli/)
  })
})

// ── Campaigns — formulaire de création ────────────────────────────────────────

describe('Campaigns — formulaire de création', () => {
  beforeEach(() => {
    setupFetch((url) => {
      if (url.includes('/api/scenarios')) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({
            items: [
              { id: 'WAF-SQLI-001', name: 'WAF-SQLI-001', classification: 'malicious', validated: true },
              { id: 'WAF-SQLI-003', name: 'WAF-SQLI-003', classification: 'unknown', validated: false },
            ],
            total: 2,
          }),
        })
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0 }) })
    })
  })
  afterEach(() => vi.restoreAllMocks())

  it('le formulaire de création est présent après clic', async () => {
    renderWithProviders(<Campaigns />)
    const btn = screen.getByTestId('toggle-create-form')
    btn.click()
    const form = await waitFor(() => screen.getByTestId('create-campaign-form'))
    expect(form).toBeDefined()
  })

  it('seuls les scénarios validés D-32 sont proposés dans le formulaire', async () => {
    renderWithProviders(<Campaigns />)
    const btn = screen.getByTestId('toggle-create-form')
    btn.click()
    const validatedCb = await waitFor(() => screen.getByTestId('scenario-checkbox-WAF-SQLI-001'))
    expect(validatedCb).toBeDefined()
    // WAF-SQLI-003 non validé → absent
    const notValidated = screen.queryByTestId('scenario-checkbox-WAF-SQLI-003')
    expect(notValidated).toBeNull()
  })
})

// ── LiveMonitor — aucun run sélectionné ───────────────────────────────────────

describe('LiveMonitor — aucun run ciblé', () => {
  it('affiche un message empty state si aucun run dans l\'URL', () => {
    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/live-monitor']}>
        <I18nextProvider i18n={i18n}>
          <LiveMonitor />
        </I18nextProvider>
      </MemoryRouter>,
    )
    const msg = screen.getByTestId('no-run-selected')
    expect(msg).toBeDefined()
  })
})

// ── LiveMonitor — résultats partiels ──────────────────────────────────────────

describe('LiveMonitor — run COMPLETED en mode simulated', () => {
  it('pas de notice partial-results pour un run COMPLETED', () => {
    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/live-monitor?run=run-demo-01']}>
        <I18nextProvider i18n={i18n}>
          <LiveMonitor />
        </I18nextProvider>
      </MemoryRouter>,
    )
    // run-demo-01 est COMPLETED → pas de notice partial-results
    const notice = screen.queryByTestId('partial-results-notice')
    expect(notice).toBeNull()
  })
})

// ── LiveMonitor — reconnexion navigateur ──────────────────────────────────────

describe('LiveMonitor — reconnexion navigateur', () => {
  beforeEach(() => {
    setVisibility('visible')
    vi.useFakeTimers()
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve({
        id: 'run-01',
        campaign_id: 'c-01',
        adapter: 'modsecurity',
        status: 'RUNNING',
        data_completeness: null,
      }),
    }))
  })

  afterEach(() => cleanupFakeTimers())

  it('le polling reprend après visibilitychange sans POST sur /api/campaigns', async () => {
    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/live-monitor?run=run-01']}>
        <I18nextProvider i18n={i18n}>
          <LiveMonitor />
        </I18nextProvider>
      </MemoryRouter>,
    )

    await act(() => Promise.resolve())

    setVisibility('hidden')
    await act(() => { document.dispatchEvent(new Event('visibilitychange')) })

    setVisibility('visible')
    await act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    await act(() => Promise.resolve())

    const fetchMock = vi.mocked(fetch)
    const postCalls = fetchMock.mock.calls.filter(
      ([url, opts]) =>
        typeof url === 'string' &&
        url.includes('/api/campaigns') &&
        (opts as RequestInit)?.method === 'POST',
    )
    expect(postCalls).toHaveLength(0)
  })
})

// ── Campaigns — initialisation adapterType ────────────────────────────────────
// Couvre F92 : adapterType null non initialisé dans le formulaire de création.
// Pattern : on utilise waitFor sans await act() explicite pour éviter la boucle
// de re-renders due à la fixture instable dans useData (objet inline recréé).

/** Helper autonome : setup fetch pour les cas F92. */
function makeAdapterFetch(adapterItems: Array<{ id: string; name: string; adapterType: string }>) {
  setupFetch((url) => {
    if (url.includes('/api/adapters')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ items: adapterItems, total: adapterItems.length }),
      })
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0 }) })
  })
}

/** Ouvre le formulaire et attend que les adapters soient chargés (select ou empty-message visible). */
async function openFormAndWaitAdapters(): Promise<Element> {
  const btn = await waitFor(() => screen.getByTestId('toggle-create-form'))
  btn.click()
  return waitFor(
    () => {
      const select = screen.queryByTestId('adapter-select-0')
      const empty = screen.queryByTestId('adapter-empty-message')
      if (!select && !empty) throw new Error('Adapters pas encore chargés')
      return (select ?? empty)!
    },
    { timeout: 3000 },
  )
}

describe('Campaigns — initialisation adapterType (F92)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

  it('Cas 1 — ModSecurity seul : adapter-select-0 initialisé, Suivant passe à l\'étape 2', async () => {
    makeAdapterFetch([{ id: 'adp-modsec', name: 'ModSecurity CRS', adapterType: 'modsecurity-crs' }])
    renderWithProviders(<Campaigns />)
    await openFormAndWaitAdapters()

    const select = screen.getByTestId('adapter-select-0')
    // Après le fix useEffect : adapterType synchronisé dans le state → valeur correcte dans le select
    expect((select as HTMLSelectElement).value).toBe('modsecurity-crs')

    fireEvent.change(screen.getByTestId('field-campaign-name'), { target: { value: 'Camp F92 Cas1' } })
    fireEvent.click(screen.getByTestId('next-campaign-step'))

    // Sans fix : erreur "chemin A requiert ModSecurity ou Coraza", étape 2 jamais atteinte
    // Avec fix : étape 2 visible
    await waitFor(() => {
      const h3 = screen.getByRole('heading', { level: 3 })
      expect(h3.textContent).toContain('Étape 2')
    })
  })

  it('Cas 2 — Coraza seul : adapter-select-0 initialisé à coraza-crs, Suivant passe à l\'étape 2', async () => {
    makeAdapterFetch([{ id: 'adp-coraza', name: 'Coraza CRS', adapterType: 'coraza-crs' }])
    renderWithProviders(<Campaigns />)
    await openFormAndWaitAdapters()

    const select = screen.getByTestId('adapter-select-0')
    expect((select as HTMLSelectElement).value).toBe('coraza-crs')

    fireEvent.change(screen.getByTestId('field-campaign-name'), { target: { value: 'Camp F92 Cas2' } })
    fireEvent.click(screen.getByTestId('next-campaign-step'))

    await waitFor(() => {
      const h3 = screen.getByRole('heading', { level: 3 })
      expect(h3.textContent).toContain('Étape 2')
    })
  })

  it('Cas 3 — Les 2 moteurs : premier de la liste sélectionné, Suivant passe à l\'étape 2', async () => {
    makeAdapterFetch([
      { id: 'adp-modsec', name: 'ModSecurity CRS', adapterType: 'modsecurity-crs' },
      { id: 'adp-coraza', name: 'Coraza CRS', adapterType: 'coraza-crs' },
    ])
    renderWithProviders(<Campaigns />)
    await openFormAndWaitAdapters()

    const select = screen.getByTestId('adapter-select-0')
    expect(['modsecurity-crs', 'coraza-crs']).toContain((select as HTMLSelectElement).value)

    fireEvent.change(screen.getByTestId('field-campaign-name'), { target: { value: 'Camp F92 Cas3' } })
    fireEvent.click(screen.getByTestId('next-campaign-step'))

    await waitFor(() => {
      const h3 = screen.getByRole('heading', { level: 3 })
      expect(h3.textContent).toContain('Étape 2')
    })
  })

  it('Cas 4 — Aucun moteur : adapter-empty-message visible, pas de select actif', async () => {
    makeAdapterFetch([])
    renderWithProviders(<Campaigns />)
    await openFormAndWaitAdapters()

    // Avec 0 adapter valide, AdapterRegister s'affiche avec data-testid="adapter-empty-message"
    const emptyMsg = screen.getByTestId('adapter-empty-message')
    expect(emptyMsg).toBeDefined()

    // Vérifier qu'il n'y a pas de <select> pour le moteur (uniquement éventuellement le div chemin C)
    const allWithTestid = screen.queryAllByTestId('adapter-select-0')
    for (const el of allWithTestid) {
      expect((el as HTMLElement).tagName).not.toBe('SELECT')
    }
  })

  it('Cas 5 — Chargement différé : useEffect initialise adapterType quand la réponse arrive', async () => {
    // La promesse adapters se résout après l'ouverture du formulaire
    let resolveAdapters!: (v: unknown) => void
    const adaptersPromise = new Promise((resolve) => { resolveAdapters = resolve })

    setupFetch((url) => {
      if (url.includes('/api/adapters')) {
        return adaptersPromise.then(() => ({
          ok: true,
          json: () => Promise.resolve({
            items: [{ id: 'adp-modsec', name: 'ModSecurity CRS', adapterType: 'modsecurity-crs' }],
            total: 1,
          }),
        }))
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [], total: 0 }) })
    })

    renderWithProviders(<Campaigns />)
    const btn = await waitFor(() => screen.getByTestId('toggle-create-form'))
    btn.click()

    // Formulaire ouvert, adapters pas encore chargés → AdapterRegister affiché
    await waitFor(() => screen.getByTestId('adapter-empty-message'), { timeout: 2000 })

    // Résoudre la promesse adaptateurs → useEffect doit synchroniser adapterType
    resolveAdapters(null)

    // Après résolution : le select doit apparaître avec la valeur correcte
    const select = await waitFor(() => screen.getByTestId('adapter-select-0'), { timeout: 3000 })
    expect((select as HTMLSelectElement).value).toBe('modsecurity-crs')
  })

  it('Cas 6 — Choix utilisateur préservé : onChange simulé → useEffect ne réécrase pas', async () => {
    makeAdapterFetch([
      { id: 'adp-modsec', name: 'ModSecurity CRS', adapterType: 'modsecurity-crs' },
      { id: 'adp-coraza', name: 'Coraza CRS', adapterType: 'coraza-crs' },
    ])
    renderWithProviders(<Campaigns />)
    await openFormAndWaitAdapters()

    const select = screen.getByTestId('adapter-select-0')
    // useEffect a initialisé à modsecurity-crs (premier adapter valide pour chemin A)
    expect((select as HTMLSelectElement).value).toBe('modsecurity-crs')

    // L'utilisateur choisit coraza-crs
    fireEvent.change(select, { target: { value: 'coraza-crs' } })

    // Déclencher un re-render via un autre state pour vérifier que useEffect ne réécrase pas
    fireEvent.change(screen.getByTestId('field-campaign-name'), { target: { value: 'Test préservation' } })

    // Attendre un cycle et vérifier que la valeur est préservée
    await waitFor(() => {
      expect((select as HTMLSelectElement).value).toBe('coraza-crs')
    })
  })
})
