// Tests LOT-14 F62 — Journey Declarative
//
// Cas couverts :
//   1. WorkshopDialog — theoretical : aucun bouton CTA
//   2. WorkshopDialog — administrative : aucun bouton CTA
//   3. WorkshopDialog — practical sans destination ni caps : aucun bouton CTA
//   4. WorkshopDialog — practical + caps + pas de destination : bouton cta_verify visible
//   5. WorkshopDialog — practical + destination + requires_checkpoint : bouton cta_prepare_navigate
//   6. WorkshopDialog — practical + destination + no checkpoint : bouton cta_verify_navigate
//   7. Investigation — ?tab=playground dans l'URL : onglet Playground actif au montage

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import { WorkshopDialog } from '@/components/app/WorkshopDialog'
import Investigation from '@/routes/Investigation'

// ── Helpers ───────────────────────────────────────────────────────────────────

function mockFetchWorkshopContent(id: string) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      if (url.includes(`/api/learning/workshops/${id}`)) {
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({ content_md: `# ${id}\n\nContenu de test.` }),
        })
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`))
    }),
  )
}

function wrapDialog(ui: React.ReactElement, path = '/learning') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nextProvider i18n={i18n}>{ui}</I18nextProvider>
    </MemoryRouter>,
  )
}

function wrapInvestigation(path = '/investigation') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <I18nextProvider i18n={i18n}>
        <Investigation />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

/** Rendu d'un WorkshopDialog avec le dialog déjà ouvert (trigger auto). */
async function renderOpenDialog(props: Partial<React.ComponentProps<typeof WorkshopDialog>> = {}) {
  const id = props.workshopId ?? 'W-TEST'
  mockFetchWorkshopContent(id)
  const defaults: React.ComponentProps<typeof WorkshopDialog> = {
    workshopId: id,
    workshopTitle: 'Atelier de test',
    workshopStatus: 'READY',
    requiresCheckpoint: false,
    isStartable: true,
    missingCapabilities: [],
    hasRequiredCapabilities: false,
    nature: undefined,
    destinationPath: null,
    destinationTab: null,
    destinationLabel: null,
    metadataWarnings: [],
    onStart: vi.fn(),
    starting: false,
    startError: null,
    startSuccess: false,
    children: <button data-testid="open-trigger">Consulter</button>,
  }
  wrapDialog(<WorkshopDialog {...defaults} {...props} />)
  // Ouvrir le dialog
  fireEvent.click(screen.getByTestId('open-trigger'))
  // Attendre le chargement du contenu
  await waitFor(() => expect(screen.queryByLabelText('Chargement…')).toBeNull(), { timeout: 3000 })
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── Cas 1 : theoretical — aucun bouton CTA ────────────────────────────────────

describe('WorkshopDialog — CTA : theoretical', () => {
  it('aucun bouton start-btn si nature=theoretical', async () => {
    await renderOpenDialog({ nature: 'theoretical', hasRequiredCapabilities: false })
    expect(screen.queryByTestId('start-btn-W-TEST')).toBeNull()
  })
})

// ── Cas 2 : administrative — aucun bouton CTA ─────────────────────────────────

describe('WorkshopDialog — CTA : administrative', () => {
  it('aucun bouton start-btn si nature=administrative', async () => {
    await renderOpenDialog({ nature: 'administrative', hasRequiredCapabilities: false })
    expect(screen.queryByTestId('start-btn-W-TEST')).toBeNull()
  })
})

// ── Cas 3 : practical sans destination ni caps — aucun CTA ────────────────────

describe('WorkshopDialog — CTA : practical sans destination ni caps', () => {
  it('aucun bouton start-btn si practical sans caps ni destination', async () => {
    await renderOpenDialog({
      nature: 'practical',
      hasRequiredCapabilities: false,
      destinationPath: null,
    })
    expect(screen.queryByTestId('start-btn-W-TEST')).toBeNull()
  })
})

// ── Cas 4 : practical + caps + pas de destination → cta_verify ───────────────

describe('WorkshopDialog — CTA : practical + caps, pas de destination', () => {
  it('bouton cta_verify visible', async () => {
    i18n.changeLanguage('fr')
    await renderOpenDialog({
      nature: 'practical',
      hasRequiredCapabilities: true,
      destinationPath: null,
    })
    const btn = screen.getByTestId('start-btn-W-TEST')
    expect(btn).toBeTruthy()
    expect(btn.textContent).toContain('Vérifier la configuration')
  })
})

// ── Cas 5 : practical + destination + checkpoint → cta_prepare_navigate ───────

describe('WorkshopDialog — CTA : practical + destination + checkpoint', () => {
  it('bouton cta_prepare_navigate visible', async () => {
    i18n.changeLanguage('fr')
    await renderOpenDialog({
      nature: 'practical',
      hasRequiredCapabilities: true,
      requiresCheckpoint: true,
      destinationPath: '/rule-lab',
      destinationLabel: 'Rule Lab',
    })
    const btn = screen.getByTestId('start-btn-W-TEST')
    expect(btn).toBeTruthy()
    expect(btn.textContent).toContain('Rule Lab')
    expect(btn.textContent).toContain('Préparer')
  })
})

// ── Cas 6 : practical + destination + no checkpoint → cta_verify_navigate ─────

describe('WorkshopDialog — CTA : practical + destination, pas de checkpoint', () => {
  it('bouton cta_verify_navigate visible', async () => {
    i18n.changeLanguage('fr')
    await renderOpenDialog({
      nature: 'practical',
      hasRequiredCapabilities: true,
      requiresCheckpoint: false,
      destinationPath: '/benchmark',
      destinationLabel: 'Benchmark',
    })
    const btn = screen.getByTestId('start-btn-W-TEST')
    expect(btn).toBeTruthy()
    expect(btn.textContent).toContain('Benchmark')
    expect(btn.textContent).toContain('Vérifier')
  })
})

// ── Cas 7 : Investigation — ?tab=playground → onglet Playground actif ─────────

describe('Investigation — activeTab piloté par ?tab=', () => {
  it('onglet playground actif quand ?tab=playground dans l\'URL', () => {
    wrapInvestigation('/investigation?tab=playground')
    // Le bouton de l'onglet playground doit être marqué actif (aria-pressed=true)
    const playgroundTab = screen.getByTestId('tab-playground')
    expect(playgroundTab.getAttribute('aria-pressed')).toBe('true')
    // L'onglet analyse ne doit pas être actif
    const analyseTab = screen.getByTestId('tab-analyse')
    expect(analyseTab.getAttribute('aria-pressed')).toBe('false')
  })

  it('onglet analyse actif par défaut (pas de ?tab=)', () => {
    wrapInvestigation('/investigation')
    const analyseTab = screen.getByTestId('tab-analyse')
    expect(analyseTab.getAttribute('aria-pressed')).toBe('true')
  })

  it('onglet analyse actif si ?tab= invalide', () => {
    wrapInvestigation('/investigation?tab=inexistant')
    const analyseTab = screen.getByTestId('tab-analyse')
    expect(analyseTab.getAttribute('aria-pressed')).toBe('true')
  })
})
