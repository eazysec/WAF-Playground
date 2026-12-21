// Tests T-07-G — Learning Center et Checkpoints
// Items couverts : atelier PLANNED sans bouton démarrer, checkpoint factory/instructor
// protégés, création en run actif refusée, data_completeness vue formateur,
// liste vide sans erreur fatale, FR/EN libellés.

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import Learning from '@/routes/Learning'
import Checkpoints from '@/routes/Checkpoints'

// ── Helpers ───────────────────────────────────────────────────────────────────

const baseWorkshops = {
  items: [
    {
      id: 'W-01',
      title: 'Introduction',
      status: 'READY' as const,
      min_lot: 1,
      level: 'débutant',
      duration_min: 30,
      prerequisites: [],
      required_capabilities: [],
    },
    {
      id: 'W-05',
      title: 'Analyse Studio D5',
      status: 'PLANNED' as const,
      min_lot: 7,
      level: 'intermédiaire',
      duration_min: 60,
      prerequisites: ['W-01'],
      required_capabilities: ['detection'],
    },
  ],
}

const baseCheckpoints = {
  items: [
    {
      id: 'ckpt-factory-01',
      name: 'factory-baseline',
      role: 'factory' as const,
      created_at: '2026-12-01T00:00:00Z',
      corpus_hash: 'sha256:abc123',
      image_digest: 'sha256:def456',
    },
    {
      id: 'ckpt-instructor-01',
      name: 'instructor-waf101',
      role: 'instructor' as const,
      created_at: '2026-12-15T10:00:00Z',
      corpus_hash: 'sha256:abc123',
      image_digest: 'sha256:def456',
    },
    {
      id: 'ckpt-user-01',
      name: 'user-snapshot',
      role: 'user' as const,
      created_at: '2026-12-20T10:00:00Z',
      corpus_hash: 'sha256:abc123',
      image_digest: 'sha256:def456',
    },
  ],
}

function mockFetchMulti(handlers: Record<string, unknown>) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      for (const [pattern, data] of Object.entries(handlers)) {
        if (url.includes(pattern)) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(data) })
        }
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`))
    }),
  )
}

function mockFetchSingle(data: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(data) }),
  )
}

function mockFetchError(url: string) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((u: string) => {
      if (u.includes(url)) return Promise.resolve({ ok: false, status: 404, statusText: 'Not Found' })
      return Promise.resolve({ ok: true, json: () => Promise.resolve({}) })
    }),
  )
}

function renderLearning(lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <MemoryRouter initialEntries={['/learning']}>
      <I18nextProvider i18n={i18n}>
        <Learning />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

function renderCheckpoints(lng = 'fr') {
  i18n.changeLanguage(lng)
  return render(
    <MemoryRouter initialEntries={['/checkpoints']}>
      <I18nextProvider i18n={i18n}>
        <Checkpoints />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── Item : atelier PLANNED → bouton Démarrer absent ──────────────────────────

describe('T-07-G — atelier PLANNED : bouton Démarrer absent', () => {
  it('affiche le bouton Démarrer pour W-01 (READY) mais pas pour W-05 (PLANNED)', async () => {
    mockFetchSingle(baseWorkshops)
    renderLearning()

    await waitFor(() => screen.getByTestId('workshop-list'))

    // W-01 READY → bouton présent
    expect(screen.getByTestId('start-btn-W-01')).toBeTruthy()

    // W-05 PLANNED → bouton absent
    expect(screen.queryByTestId('start-btn-W-05')).toBeNull()

    // W-05 affiche un message d'indisponibilité
    expect(screen.getByTestId('unavailable-W-05')).toBeTruthy()
  })

  it('affiche un indicateur de statut PLANNED distinct de READY', async () => {
    mockFetchSingle(baseWorkshops)
    renderLearning()

    await waitFor(() => screen.getByTestId('workshop-list'))

    // Les 2 badges de statut sont présents et distincts
    expect(screen.getByTestId('status-badge-READY')).toBeTruthy()
    expect(screen.getByTestId('status-badge-PLANNED')).toBeTruthy()
    expect(screen.getByTestId('status-badge-READY').textContent).not.toBe(
      screen.getByTestId('status-badge-PLANNED').textContent,
    )
  })
})

// ── Item : checkpoint factory/instructor protégés ─────────────────────────────

describe('T-07-G — checkpoint factory/instructor : boutons Supprimer et Modifier absents', () => {
  it('les checkpoints factory et instructor n\u2019ont pas de bouton delete ni edit', async () => {
    // useData appelle fetch pour /api/checkpoints ET /api/runs/active
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/runs/active': null,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    // factory : pas de delete, pas d'edit
    expect(screen.queryByTestId('delete-btn-ckpt-factory-01')).toBeNull()
    expect(screen.queryByTestId('edit-btn-ckpt-factory-01')).toBeNull()

    // instructor : pas de delete, pas d'edit
    expect(screen.queryByTestId('delete-btn-ckpt-instructor-01')).toBeNull()
    expect(screen.queryByTestId('edit-btn-ckpt-instructor-01')).toBeNull()

    // Les notices de protection sont affichées
    expect(screen.getByTestId('protected-notice-ckpt-factory-01')).toBeTruthy()
    expect(screen.getByTestId('protected-notice-ckpt-instructor-01')).toBeTruthy()
  })

  it('les checkpoints user n\u2019ont pas de notice de protection', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/runs/active': null,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    expect(screen.queryByTestId('protected-notice-ckpt-user-01')).toBeNull()
  })
})

// ── Item : création checkpoint en run actif → refus immédiat ─────────────────

describe('T-07-G — création checkpoint en run actif : refus immédiat', () => {
  it('désactive le bouton et affiche l\u2019erreur si run actif', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/runs/active': { id: 'run-01', status: 'RUNNING' },
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    // Le bouton est désactivé
    const createBtn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(createBtn.disabled).toBe(true)

    // Le message d'erreur est affiché
    expect(screen.getByTestId('run-active-error')).toBeTruthy()
  })

  it('le bouton est actif quand aucun run actif', async () => {
    // /api/runs/active retourne 404 → useData status=error → hasActiveRun=false
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/runs/active': null,
    })
    // Pour que /api/runs/active retourne 404 (pas de run actif)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/checkpoints')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(baseCheckpoints) })
        }
        if (url.includes('/api/runs/active')) {
          return Promise.resolve({ ok: false, status: 404, statusText: 'Not Found' })
        }
        return Promise.reject(new Error(`Unexpected URL: ${url}`))
      }),
    )
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const createBtn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(createBtn.disabled).toBe(false)
    expect(screen.queryByTestId('run-active-error')).toBeNull()
  })
})

// ── Item : data_completeness dans la vue formateur ────────────────────────────

describe('T-07-G — data_completeness dans la vue formateur', () => {
  it('affiche data_completeness pour chaque atelier en mode formateur', async () => {
    mockFetchSingle(baseWorkshops)
    renderLearning()
    const user = userEvent.setup()

    await waitFor(() => screen.getByTestId('workshop-list'))

    // Ouvre la vue formateur
    await user.click(screen.getByTestId('instructor-view-btn'))

    // La section formateur est visible pour chaque atelier
    expect(screen.getByTestId('instructor-view-W-01')).toBeTruthy()
    expect(screen.getByTestId('data-completeness-W-01')).toBeTruthy()
    expect(screen.getByTestId('data-completeness-W-01').textContent!.length).toBeGreaterThan(0)
  })
})

// ── Item : liste vide → pas d'erreur fatale ────────────────────────────────────

describe('T-07-G — liste vide sans erreur fatale', () => {
  it('Learning : liste vide → message empty_state, pas d\u2019erreur', async () => {
    mockFetchSingle({ items: [] })
    renderLearning()

    await waitFor(() => screen.getByTestId('workshops-empty'))

    expect(screen.queryByTestId('workshops-error')).toBeNull()
  })

  it('Checkpoints : liste vide → message empty_state, pas d\u2019erreur', async () => {
    mockFetchMulti({
      '/api/checkpoints': { items: [] },
      '/api/runs/active': null,
    })
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/checkpoints')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve({ items: [] }) })
        }
        return Promise.resolve({ ok: false, status: 404, statusText: 'Not Found' })
      }),
    )
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoints-empty'))

    expect(screen.queryByTestId('checkpoints-error')).toBeNull()
  })
})

// ── Item : libellés FR/EN ─────────────────────────────────────────────────────

describe('T-07-G — libellés FR/EN ateliers et checkpoints', () => {
  it('les libellés Learning sont différents en FR et EN', () => {
    const frTitle = i18n.t('learning.title', { lng: 'fr', ns: 'ui' })
    const enTitle = i18n.t('learning.title', { lng: 'en', ns: 'ui' })
    expect(frTitle.toLowerCase()).toContain('apprentissage')
    expect(enTitle.toLowerCase()).toContain('learning')
    expect(frTitle).not.toBe(enTitle)
    expect(i18n.t('learning.start_workshop', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('learning.start_workshop', { lng: 'en', ns: 'ui' }),
    )
    expect(i18n.t('learning.planned_unavailable', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('learning.planned_unavailable', { lng: 'en', ns: 'ui' }),
    )
  })

  it('les libellés Checkpoints sont différents en FR et EN', () => {
    expect(i18n.t('checkpoints.title', { lng: 'fr', ns: 'ui' })).toBe('Points de contrôle')
    expect(i18n.t('checkpoints.title', { lng: 'en', ns: 'ui' })).not.toBe(
      i18n.t('checkpoints.title', { lng: 'fr', ns: 'ui' }),
    )
    expect(i18n.t('checkpoints.factory_protected', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('checkpoints.factory_protected', { lng: 'en', ns: 'ui' }),
    )
    expect(i18n.t('checkpoints.run_active_blocked', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('checkpoints.run_active_blocked', { lng: 'en', ns: 'ui' }),
    )
  })
})
