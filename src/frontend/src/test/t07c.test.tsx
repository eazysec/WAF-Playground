// Tests T-07-C — Lab Management (D-36, capacités, scénarios ambiguous, D-32)

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import LabManagement from '@/routes/Adapters'
import { simulatedAdapters, simulatedScenarios } from '@/fixtures/index'

// Mock fetch pour les tests composants (IS_SIMULATED=false en test env)
function mockFetch() {
  vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string) => {
    const path = typeof url === 'string' ? url : ''
    if (path.includes('/api/adapters')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: [
            { ...simulatedAdapters.active, capabilities: [...simulatedAdapters.active.capabilities] },
          ],
          total: 1,
        }),
      })
    }
    if (path.includes('/api/scenarios')) {
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({
          items: [...simulatedScenarios.items],
          total: simulatedScenarios.items.length,
        }),
      })
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) })
  }))
}

function renderLabManagement(lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <MemoryRouter>
      <I18nextProvider i18n={i18n}>
        <LabManagement />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

beforeEach(() => mockFetch())
afterEach(() => vi.restoreAllMocks())

describe('T-07-C — D-36 : 0 bouton de bascule d\'adaptateur', () => {
  it('aucun button avec un label de bascule dans le DOM (FR)', () => {
    renderLabManagement('fr')
    const buttons = screen.queryAllByRole('button')
    // Vérifie qu'aucun bouton ne contient "switch", "basculer", "changer" etc.
    for (const btn of buttons) {
      const text = btn.textContent?.toLowerCase() ?? ''
      expect(text).not.toMatch(/switch|basculer|changer|bascule/)
    }
  })

  it('aucun button avec un label de bascule dans le DOM (EN)', () => {
    renderLabManagement('en')
    const buttons = screen.queryAllByRole('button')
    for (const btn of buttons) {
      const text = btn.textContent?.toLowerCase() ?? ''
      expect(text).not.toMatch(/switch|basculer|changer|bascule/)
    }
  })

  it('le panneau moteur WAF affiche le moteur actif (F76 — switch UI remplace CLI-only)', async () => {
    // F76 a remplacé le message CLI-only (adapter-switch-cli-only) par une interface
    // de bascule complète. Le panneau "Moteur WAF" affiche désormais l'adaptateur actif.
    renderLabManagement('fr')
    const activeSection = await waitFor(() => screen.getByTestId('active-adapter'))
    expect(activeSection).toBeDefined()
  })
})

describe('T-07-C — capacités adaptateur listées', () => {
  it('la section des capacités est présente', async () => {
    renderLabManagement('fr')
    const caps = await waitFor(() => screen.getByTestId('adapter-capabilities'))
    expect(caps).toBeDefined()
    expect(caps.textContent).toContain('detection')
    expect(caps.textContent).toContain('prevention')
  })
})

describe('T-07-C — scénarios : ambiguous badge hors matrices', () => {
  it('le scénario WAF-AMBIG-001 porte le badge "hors matrices"', async () => {
    renderLabManagement('fr')
    const badge = await waitFor(() => screen.getByTestId('scenario-ambiguous-badge-WAF-AMBIG-001'))
    expect(badge).toBeDefined()
    expect(badge.textContent!.length).toBeGreaterThan(0)
  })

  it('EN : scénario WAF-AMBIG-001 badge "outside matrices"', async () => {
    renderLabManagement('en')
    const badge = await waitFor(() => screen.getByTestId('scenario-ambiguous-badge-WAF-AMBIG-001'))
    expect(badge).toBeDefined()
    expect(badge.textContent).toContain('matrices')
  })
})

describe('T-07-C — scénarios validés identifiés', () => {
  it('WAF-SQLI-001 porte le badge validé', async () => {
    renderLabManagement('fr')
    const badge = await waitFor(() => screen.getByTestId('scenario-validated-WAF-SQLI-001'))
    expect(badge).toBeDefined()
    expect(badge.textContent).toContain('validé')
  })

  it('WAF-SQLI-003 ne porte pas le badge D-32 (non validé)', async () => {
    renderLabManagement('fr')
    const notValidated = await waitFor(() => screen.getByTestId('scenario-not-validated-WAF-SQLI-003'))
    expect(notValidated).toBeDefined()
    expect(notValidated.textContent).not.toContain('D-32')
  })
})

describe('T-07-C — adaptateur actif présent', () => {
  it('l\'adaptateur actif est affiché', async () => {
    renderLabManagement('fr')
    const adapter = await waitFor(() => screen.getByTestId('active-adapter'))
    expect(adapter).toBeDefined()
    expect(adapter.textContent).toContain('ModSecurity')
  })
})
