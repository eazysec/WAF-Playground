// Tests LOT-09 UX — Corrections d'audit d'interface V1
//
// Items couverts (audit Codex 2026-12-23) :
//   - Sidebar : noms accessibles en mode collapsed, bouton de repli aria-expanded
//   - Checkpoints dans le menu de navigation
//   - Settings : sélecteur de langue FR/EN rendu et fonctionnel
//   - Scenarios : notice V1, lien vers /adapters, liste des scénarios
//   - Events : notice V1, liens vers /monitor et /investigation
//   - Investigation : "Prototype T-01-G" absent, badge "Données simulées" présent
//   - App : route inconnue → page 404 avec lien tableau de bord
//   - Reports : complétude traduite (pas de valeur brute anglaise)
//   - Live Monitor : état vide décrit ce que l'utilisateur verra
//   - i18n : lang attribute synchronisé avec la langue active

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import { Sidebar } from '@/components/app/Sidebar'
import Settings from '@/routes/Settings'
import Scenarios from '@/routes/Scenarios'
import Events from '@/routes/Events'
import Investigation from '@/routes/Investigation'
import App from '@/App'
import Reports from '@/routes/Reports'
import LiveMonitor from '@/routes/LiveMonitor'

// ── Helpers ───────────────────────────────────────────────────────────────────

function mockFetch(data: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(data) }),
  )
}

function mockFetchMulti(handlers: Record<string, unknown>) {
  const sorted = Object.entries(handlers).sort(([a], [b]) => b.length - a.length)
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      for (const [pattern, data] of sorted) {
        if (url.includes(pattern)) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(data) })
        }
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`))
    }),
  )
}

function wrap(ui: React.ReactElement, initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <I18nextProvider i18n={i18n}>
        {ui}
      </I18nextProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── Sidebar : accessibilité en mode collapsed ─────────────────────────────────

describe('Sidebar — collapsed : noms accessibles', () => {
  it('chaque lien a un aria-label en mode collapsed', () => {
    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/']}>
        <I18nextProvider i18n={i18n}>
          <Sidebar collapsed={true} onToggle={() => {}} />
        </I18nextProvider>
      </MemoryRouter>,
    )
    // En mode collapsed, tous les liens doivent avoir un aria-label non vide
    const links = screen.getAllByRole('link')
    for (const link of links) {
      const label = link.getAttribute('aria-label') ?? ''
      expect(label.trim().length, `Lien sans aria-label : ${link.outerHTML}`).toBeGreaterThan(0)
    }
  })

  it('bouton de repli a aria-expanded=true quand le menu est ouvert', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <I18nextProvider i18n={i18n}>
          <Sidebar collapsed={false} onToggle={() => {}} />
        </I18nextProvider>
      </MemoryRouter>,
    )
    const btn = screen.getByRole('button')
    expect(btn.getAttribute('aria-expanded')).toBe('true')
  })

  it('bouton de repli a aria-expanded=false quand le menu est réduit', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <I18nextProvider i18n={i18n}>
          <Sidebar collapsed={true} onToggle={() => {}} />
        </I18nextProvider>
      </MemoryRouter>,
    )
    const btn = screen.getByRole('button')
    expect(btn.getAttribute('aria-expanded')).toBe('false')
  })
})

// ── Sidebar : Points de contrôle dans le menu ─────────────────────────────────

describe('Sidebar — checkpoints dans le menu', () => {
  it('un lien vers /checkpoints est présent dans la navigation', () => {
    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/']}>
        <I18nextProvider i18n={i18n}>
          <Sidebar collapsed={false} onToggle={() => {}} />
        </I18nextProvider>
      </MemoryRouter>,
    )
    const links = screen.getAllByRole('link')
    const checkpointsLink = links.find(l => l.getAttribute('href') === '/checkpoints')
    expect(checkpointsLink, 'Lien /checkpoints absent de la Sidebar').toBeTruthy()
  })
})

// ── Settings : sélecteur de langue ────────────────────────────────────────────

describe('Settings — sélecteur de langue', () => {
  it('affiche 2 options de langue : FR et EN', () => {
    i18n.changeLanguage('fr')
    wrap(<Settings />)
    const radios = screen.getAllByRole('radio')
    expect(radios.length).toBe(2)
  })

  it('la radio FR est cochée quand la langue est FR', () => {
    i18n.changeLanguage('fr')
    wrap(<Settings />)
    const frRadio = screen.getByTestId('lang-radio-fr') as HTMLInputElement
    expect(frRadio.checked).toBe(true)
  })

  it('cliquer sur EN change la langue', async () => {
    i18n.changeLanguage('fr')
    const user = userEvent.setup()
    wrap(<Settings />)
    const enRadio = screen.getByTestId('lang-radio-en')
    await user.click(enRadio)
    expect(i18n.language).toBe('en')
    // Remettre en français pour ne pas affecter les autres tests
    i18n.changeLanguage('fr')
  })
})

// ── Scenarios : notice V1 et liste ───────────────────────────────────────────

describe('Scenarios — notice V1 et lien adaptateurs', () => {
  it('affiche une notice V1 et un lien vers /adapters', async () => {
    i18n.changeLanguage('fr')
    mockFetch({
      items: [
        { id: 'WAF-SQLI-001', name: 'WAF-SQLI-001', classification: 'malicious', validated: true },
      ],
      total: 1,
    })
    wrap(<Scenarios />)

    await waitFor(() => screen.getByTestId('scenarios-v1-notice'))
    const link = screen.getByTestId('scenarios-adapters-link')
    expect(link.getAttribute('href')).toBe('/adapters')
  })

  it('la notice ne contient pas "Stub T-01-F"', () => {
    i18n.changeLanguage('fr')
    mockFetch({ items: [], total: 0 })
    wrap(<Scenarios />)
    expect(screen.queryByText(/Stub T-01-F/)).toBeNull()
  })
})

// ── Events : notice V1 et liens ──────────────────────────────────────────────

describe('Events — notice V1 et liens', () => {
  it('affiche un lien vers /monitor', () => {
    i18n.changeLanguage('fr')
    wrap(<Events />)
    const link = screen.getByTestId('events-monitor-link')
    expect(link.getAttribute('href')).toBe('/monitor')
  })

  it('affiche un lien vers /investigation', () => {
    wrap(<Events />)
    const link = screen.getByTestId('events-investigation-link')
    expect(link.getAttribute('href')).toBe('/investigation')
  })

  it('ne contient pas "Stub T-01-F"', () => {
    wrap(<Events />)
    expect(screen.queryByText(/Stub T-01-F/)).toBeNull()
  })
})

// ── Investigation : pas de référence interne ──────────────────────────────────

describe('Investigation — libellés visibles', () => {
  it('"Prototype T-01-G" absent du rendu', () => {
    i18n.changeLanguage('fr')
    wrap(<Investigation />)
    expect(screen.queryByText(/Prototype T-01-G/)).toBeNull()
  })

  it('"Données simulées" présent dans le badge', () => {
    wrap(<Investigation />)
    expect(screen.getByTestId('simulated-badge')).toBeTruthy()
    expect(screen.getByTestId('simulated-badge').textContent).toContain('simulées')
  })
})

// ── App : route inconnue → 404 ────────────────────────────────────────────────

describe('App — route inconnue', () => {
  it('affiche la page 404 pour une URL inconnue', async () => {
    i18n.changeLanguage('fr')
    mockFetchMulti({
      '/api/health': { status: 'healthy', watchdog: { status: 'HEALTHY', last_heartbeat: null }, isolation: { status: 'HEALTHY' } },
      '/api/campaigns': { items: [], total: 0 },
    })
    render(
      <MemoryRouter initialEntries={['/url-inconnue-xyz']}>
        <I18nextProvider i18n={i18n}>
          <App />
        </I18nextProvider>
      </MemoryRouter>,
    )
    await waitFor(() => screen.getByTestId('not-found'))
  })

  it('la page 404 contient un lien vers le tableau de bord', async () => {
    i18n.changeLanguage('fr')
    mockFetchMulti({
      '/api/health': { status: 'healthy', watchdog: { status: 'HEALTHY', last_heartbeat: null }, isolation: { status: 'HEALTHY' } },
    })
    render(
      <MemoryRouter initialEntries={['/url-inconnue-xyz']}>
        <I18nextProvider i18n={i18n}>
          <App />
        </I18nextProvider>
      </MemoryRouter>,
    )
    await waitFor(() => screen.getByTestId('not-found-home-link'))
    const link = screen.getByTestId('not-found-home-link')
    expect(link.getAttribute('href')).toBe('/')
  })
})

// ── Reports : complétude traduite (pas de valeur brute anglaise) ──────────────

describe('Reports — complétude traduite', () => {
  it('affiche "Partielle" (pas "partial") en français pour data_completeness=partial', async () => {
    i18n.changeLanguage('fr')
    mockFetch({
      items: [{
        runId: 'run-p1',
        campaignId: 'c1',
        campaignName: null,
        experimentId: null,
        executionPath: null,
        adapterType: 'modsecurity',
        targetMode: null,
        completedAt: null,
        dataCompleteness: 'partial',
        htmlUrl: '/api/runs/run-p1/reports/html',
        jsonUrl: '/api/runs/run-p1/reports/json',
      }],
    })
    render(
      <MemoryRouter><I18nextProvider i18n={i18n}><Reports /></I18nextProvider></MemoryRouter>,
    )
    await waitFor(() => screen.getByTestId('data-completeness-run-p1'))
    const el = screen.getByTestId('data-completeness-run-p1')
    expect(el.textContent).not.toContain('partial')
    expect(el.textContent).toContain('Partielle')
  })

  it('affiche "Partial" (pas "partial") en anglais pour data_completeness=partial', async () => {
    i18n.changeLanguage('en')
    mockFetch({
      items: [{
        runId: 'run-p2',
        campaignId: 'c1',
        campaignName: null,
        experimentId: null,
        executionPath: null,
        adapterType: 'modsecurity',
        targetMode: null,
        completedAt: null,
        dataCompleteness: 'partial',
        htmlUrl: '/api/runs/run-p2/reports/html',
        jsonUrl: '/api/runs/run-p2/reports/json',
      }],
    })
    render(
      <MemoryRouter><I18nextProvider i18n={i18n}><Reports /></I18nextProvider></MemoryRouter>,
    )
    await waitFor(() => screen.getByTestId('data-completeness-run-p2'))
    const el = screen.getByTestId('data-completeness-run-p2')
    // "Partial" (majuscule) doit être présent — pas "partial" seul (brut anglais)
    expect(el.textContent).toContain('Partial')
    i18n.changeLanguage('fr')
  })
})

// ── Live Monitor : état vide descriptif ───────────────────────────────────────

describe('LiveMonitor — état vide', () => {
  it('affiche un message décrivant ce que montre cet écran (pas juste "Aucun élément")', () => {
    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/monitor']}>
        <I18nextProvider i18n={i18n}>
          <LiveMonitor />
        </I18nextProvider>
      </MemoryRouter>,
    )
    const emptyEl = screen.getByTestId('no-run-selected')
    // Le message doit contenir plus qu'un simple "Aucun élément"
    expect(emptyEl.textContent!.trim().length).toBeGreaterThan(20)
    // "Aucun élément" seul ne doit pas être le contenu
    expect(emptyEl.textContent!.trim()).not.toBe('Aucun élément')
  })
})

// ── i18n : lang attribute synchronisé ────────────────────────────────────────

describe('i18n — lang attribute', () => {
  it('document.documentElement.lang est "fr" après changement vers FR', () => {
    i18n.changeLanguage('fr')
    expect(document.documentElement.lang).toBe('fr')
  })

  it('document.documentElement.lang est "en" après changement vers EN', () => {
    i18n.changeLanguage('en')
    expect(document.documentElement.lang).toBe('en')
    i18n.changeLanguage('fr')
  })
})
