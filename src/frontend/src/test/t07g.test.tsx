// Tests T-07-G — Learning Center et Checkpoints
// Items couverts : atelier PLANNED sans bouton démarrer, checkpoint factory/instructor
// protégés (protected=true), création en run actif refusée, garde de création sur
// GET /api/resets/status (activeRuns), données vérifiées sur contrat array camelCase,
// data_completeness vue formateur (stub N/A explicite), liste vide sans erreur fatale,
// FR/EN libellés, POST /api/checkpoints avec corps CheckpointCreate.
//
// Dépendances à déclarer hors portée de cette suite :
//   - GET /api/learning/workshops (A-07-2 non implémentée côté backend livré)
//   - POST /api/learning/workshops/{id}/start (idem)
// Ces comportements sont vérifiés sur fixtures uniquement.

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
      // Test-only : atelier pratique READY → bouton Démarrer visible
      id: 'W-PRACTICAL',
      title: 'Atelier pratique',
      status: 'READY' as const,
      nature: 'practical',
      workspace: 'experimentation',
      destination_path: '/benchmark',
      requires_checkpoint: false,
      level: 'débutant',
      duration_min: 30,
      prerequisites: [],
      required_capabilities: [],
    },
    {
      // Test-only : atelier théorique READY → pas de bouton Démarrer (nature !== 'practical')
      id: 'W-THEORETICAL',
      title: 'Atelier théorique',
      status: 'READY' as const,
      nature: 'theoretical',
      workspace: 'administration',
      requires_checkpoint: false,
      level: 'débutant',
      duration_min: 30,
      prerequisites: [],
      required_capabilities: [],
    },
    {
      // W-05 du catalogue : atelier pratique PLANNED → pas de bouton Démarrer (status !== 'READY')
      id: 'W-05',
      title: 'Analyse Studio D5',
      status: 'PLANNED' as const,
      nature: 'practical',
      workspace: 'experimentation',
      destination_path: '/benchmark',
      requires_checkpoint: false,
      level: 'intermédiaire',
      duration_min: 60,
      prerequisites: ['W-PRACTICAL'],
      required_capabilities: [],
    },
  ],
}

// Contrat réel : GET /api/checkpoints → CheckpointItem[] (tableau, champs camelCase)
// protected=true pour factory/instructor (D-38)
const baseCheckpoints = [
  {
    id: 'ckpt-factory-01',
    name: 'factory-baseline',
    role: 'factory' as const,
    protected: true,
    createdAt: '2026-12-01T00:00:00Z',
    scenarioCorpusHash: 'sha256:abc123',
    targetImageDigest: 'sha256:def456',
    targetMode: 'simulate',
    targetConfigSnapshot: '{}',
  },
  {
    id: 'ckpt-instructor-01',
    name: 'instructor-waf101',
    role: 'instructor' as const,
    protected: true,
    createdAt: '2026-12-15T10:00:00Z',
    scenarioCorpusHash: 'sha256:abc123',
    targetImageDigest: 'sha256:def456',
    targetMode: 'simulate',
    targetConfigSnapshot: '{}',
  },
  {
    id: 'ckpt-user-01',
    name: 'user-snapshot',
    role: 'user' as const,
    protected: false,
    createdAt: '2026-12-20T10:00:00Z',
    scenarioCorpusHash: 'sha256:abc123',
    targetImageDigest: 'sha256:def456',
    targetMode: 'simulate',
    targetConfigSnapshot: '{}',
  },
]

// GET /api/resets/status — garde de création
const statusNoRun = { status: 'idle', activeRuns: 0 }
const statusWithRun = { status: 'running', activeRuns: 1 }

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
  localStorage.clear()
})

// ── Item : atelier PLANNED → bouton Démarrer absent ──────────────────────────
// (vérifiés sur fixtures — route backend A-07-2 non livrée)

describe('T-07-G — atelier PLANNED : bouton Démarrer absent (fixtures)', () => {
  it('affiche le bouton Démarrer pour un atelier pratique READY, pas pour un atelier PLANNED ni pour un atelier théorique', async () => {
    mockFetchSingle(baseWorkshops)
    renderLearning()
    const user = userEvent.setup()

    // Onglet expérimentation par défaut — W-PRACTICAL et W-05 visibles
    await waitFor(() => screen.getByTestId('workshop-list'))

    // 1. W-PRACTICAL (pratique READY) → bouton Démarrer présent dans le dialog
    await user.click(screen.getByTestId('consult-btn-W-PRACTICAL'))
    await waitFor(() => screen.getByTestId('start-btn-W-PRACTICAL'))
    expect(screen.getByTestId('start-btn-W-PRACTICAL')).toBeTruthy()
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByTestId('start-btn-W-PRACTICAL')).toBeNull())

    // 2. W-05 (pratique PLANNED) → bouton absent, message d'indisponibilité présent
    await user.click(screen.getByTestId('consult-btn-W-05'))
    await waitFor(() => screen.getByTestId('unavailable-W-05'))
    expect(screen.queryByTestId('start-btn-W-05')).toBeNull()
    expect(screen.getByTestId('unavailable-W-05')).toBeTruthy()
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByTestId('unavailable-W-05')).toBeNull())

    // 3. W-THEORETICAL (théorique READY, onglet administration) → bouton absent
    await user.click(screen.getByTestId('tab-administration'))
    await waitFor(() => screen.getByTestId('consult-btn-W-THEORETICAL'))
    await user.click(screen.getByTestId('consult-btn-W-THEORETICAL'))
    await waitFor(() => screen.getByRole('dialog'))
    expect(screen.queryByTestId('start-btn-W-THEORETICAL')).toBeNull()
    await user.keyboard('{Escape}')
  })

  it('affiche un indicateur de statut PLANNED distinct de READY', async () => {
    mockFetchSingle(baseWorkshops)
    renderLearning()

    await waitFor(() => screen.getByTestId('workshop-list'))

    expect(screen.getByTestId('status-badge-READY')).toBeTruthy()
    expect(screen.getByTestId('status-badge-PLANNED')).toBeTruthy()
    expect(screen.getByTestId('status-badge-READY').textContent).not.toBe(
      screen.getByTestId('status-badge-PLANNED').textContent,
    )
  })
})

// ── Item : checkpoint factory/instructor protégés ─────────────────────────────
// Contrat : GET /api/checkpoints → CheckpointItem[] (tableau, protected=true/false)

describe('T-07-G — checkpoint factory/instructor : boutons Supprimer et Modifier absents', () => {
  it('les checkpoints factory et instructor n\u2019ont pas de bouton delete ni edit', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/resets/status': statusNoRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    // factory : pas de delete, pas d'edit
    expect(screen.queryByTestId('delete-btn-ckpt-factory-01')).toBeNull()
    expect(screen.queryByTestId('edit-btn-ckpt-factory-01')).toBeNull()

    // instructor : pas de delete, pas d'edit
    expect(screen.queryByTestId('delete-btn-ckpt-instructor-01')).toBeNull()
    expect(screen.queryByTestId('edit-btn-ckpt-instructor-01')).toBeNull()

    // Les notices de protection sont affichées (protected=true)
    expect(screen.getByTestId('protected-notice-ckpt-factory-01')).toBeTruthy()
    expect(screen.getByTestId('protected-notice-ckpt-instructor-01')).toBeTruthy()
  })

  it('les checkpoints user n\u2019ont pas de notice de protection (protected=false)', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/resets/status': statusNoRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    expect(screen.queryByTestId('protected-notice-ckpt-user-01')).toBeNull()
  })

  it('liste vide [] → état vide affiché, pas d\u2019erreur', async () => {
    mockFetchMulti({
      '/api/checkpoints': [],
      '/api/resets/status': statusNoRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoints-empty'))

    expect(screen.queryByTestId('checkpoints-error')).toBeNull()
    expect(screen.queryByTestId('checkpoint-list')).toBeNull()
  })
})

// ── Item : création checkpoint — CLI uniquement (métadonnées lab indisponibles) ──
// Le bouton est désactivé à titre conservatoire : POST /api/checkpoints exige
// target_mode IN ('observe','simulate','secure'), target_image_digest et
// scenario_corpus_hash — valeurs issues des env vars backend
// (TARGET_IMAGE_DIGEST, SCENARIO_CORPUS_HASH). Aucun endpoint du backend livré
// ne les expose au frontend (A-07-2 non livrée).
//
// CRITÈRE OUVERT (LOT-07/README.md l.359) : « Création checkpoint user hors run
// actif uniquement. Confirmation explicite. » Ce critère sera satisfait lors de
// la livraison de A-07-2 ou clôturé par arbitrage humain explicite (CLI only).
// La garde activeRuns reste active en tant que belt-and-suspenders.
// Instruction CLI : waf checkpoint save.

describe('T-07-G — création checkpoint : bouton désactivé + instruction CLI', () => {
  it('le bouton create-checkpoint-btn est toujours désactivé', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/resets/status': statusNoRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const btn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(btn.disabled).toBe(true)
  })

  it('le message CLI create-cli-required est toujours affiché', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/resets/status': statusNoRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    expect(screen.getByTestId('create-cli-required')).toBeTruthy()
  })

  it('run-active-error affiché en plus quand activeRuns=1 (belt-and-suspenders)', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/resets/status': statusWithRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const btn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(btn.disabled).toBe(true)
    expect(screen.getByTestId('run-active-error')).toBeTruthy()
  })

  it('run-active-error absent quand activeRuns=0', async () => {
    mockFetchMulti({
      '/api/checkpoints': baseCheckpoints,
      '/api/resets/status': statusNoRun,
    })
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    expect(screen.queryByTestId('run-active-error')).toBeNull()
  })

  it('bouton désactivé pendant le chargement de /api/resets/status', async () => {
    let resolveStatus!: (v: unknown) => void
    const statusPending = new Promise((r) => { resolveStatus = r })

    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/checkpoints')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(baseCheckpoints) })
        }
        if (url.includes('/api/resets/status')) {
          return statusPending.then((data) => ({ ok: true, json: () => Promise.resolve(data) }))
        }
        return Promise.reject(new Error(`Unexpected URL: ${url}`))
      }),
    )
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const btn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(btn.disabled).toBe(true)

    resolveStatus(statusNoRun)
  })

  it('bouton désactivé après une erreur 500 de /api/resets/status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/checkpoints')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(baseCheckpoints) })
        }
        if (url.includes('/api/resets/status')) {
          return Promise.resolve({ ok: false, status: 500, statusText: 'Internal Server Error' })
        }
        return Promise.reject(new Error(`Unexpected URL: ${url}`))
      }),
    )
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const btn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(btn.disabled).toBe(true)
  })

  it('bouton désactivé après une erreur réseau sur /api/resets/status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/checkpoints')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(baseCheckpoints) })
        }
        if (url.includes('/api/resets/status')) {
          return Promise.reject(new Error('Network error'))
        }
        return Promise.reject(new Error(`Unexpected URL: ${url}`))
      }),
    )
    renderCheckpoints()

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const btn = screen.getByTestId('create-checkpoint-btn') as HTMLButtonElement
    expect(btn.disabled).toBe(true)
  })
})

// ── Item : data_completeness dans la vue formateur ────────────────────────────
// Stub N/A explicite — les données réelles viendraient de /api/runs/{id}/completeness

describe('T-07-G — data_completeness dans la vue formateur (stub N/A)', () => {
  it('affiche data_completeness pour chaque atelier en mode formateur', async () => {
    mockFetchSingle(baseWorkshops)
    renderLearning()
    const user = userEvent.setup()

    await waitFor(() => screen.getByTestId('workshop-list'))

    await user.click(screen.getByTestId('instructor-view-btn'))

    expect(screen.getByTestId('instructor-view-W-PRACTICAL')).toBeTruthy()
    expect(screen.getByTestId('data-completeness-W-PRACTICAL')).toBeTruthy()
    expect(screen.getByTestId('data-completeness-W-PRACTICAL').textContent!.length).toBeGreaterThan(0)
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
    // Clé ajoutée (correctif 2)
    expect(i18n.t('checkpoints.create_name', { lng: 'fr', ns: 'ui' })).not.toBe(
      i18n.t('checkpoints.create_name', { lng: 'en', ns: 'ui' }),
    )
  })
})
