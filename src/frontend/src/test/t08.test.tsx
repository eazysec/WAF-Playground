// Tests LOT-08 — Rule Lab (frontend)
//
// Items couverts : T-08-B preview diff, T-08-B bouton Appliquer désactivé si run en vol,
// T-08-B/T-08-G TUNING_UNCERTAIN banner, T-08-B/C rollback avec confirmation,
// T-08-C exclusions affichées, T-08-B FR/EN libellés.
//
// Dépendances testées :
//   GET  /api/waf/config               → WafConfig
//   POST /api/waf/config               → { ok, op_id }
//   GET  /api/waf/config/snapshots     → WafSnapshot[]
//   POST /api/waf/rollback             → { ok }
//   GET  /api/resets/status            → { status, activeRuns }

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import RuleLab from '@/routes/RuleLab'

// ── Helpers ───────────────────────────────────────────────────────────────────

const wafConfig = { paranoia_level: 1, exclusions: [], crs_version: '4.9.0' }
const wafConfigPl2 = { paranoia_level: 2, exclusions: [], crs_version: '4.9.0' }
const emptySnapshots: unknown[] = []
const snapshotsWithOne = [
  {
    op_id: 'op-test-01',
    status: 'APPLIED',
    adapter_type: 'modsecurity-nginx-crs',
    created_at: '2026-12-21T10:00:00Z',
    snapshot_before: { paranoia_level: 1, exclusions: null },
    snapshot_after: { paranoia_level: 2, exclusions: null },
  },
]
const statusNoRun = { status: 'healthy', activeRuns: 0 }
const statusWithRun = { status: 'healthy', activeRuns: 1 }
const statusTuningUncertain = { status: 'tuning_uncertain', activeRuns: 0 }

function mockFetchMulti(handlers: Record<string, unknown>) {
  // Sort by pattern length descending so more specific patterns win over shorter ones
  // e.g. '/api/waf/config/snapshots' matches before '/api/waf/config'
  const sortedEntries = Object.entries(handlers).sort(([a], [b]) => b.length - a.length)
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      for (const [pattern, data] of sortedEntries) {
        if (url.includes(pattern)) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(data) })
        }
      }
      return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) })
    }),
  )
}

function renderRuleLab(lang = 'fr') {
  i18n.changeLanguage(lang)
  return render(
    <MemoryRouter>
      <I18nextProvider i18n={i18n}>
        <RuleLab />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
})

// ── Affichage de la configuration effective ───────────────────────────────────

describe('RuleLab — configuration effective', () => {
  it('affiche le niveau de paranoïa courant via GET /api/waf/config', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('pl-btn-1')).toHaveAttribute('aria-pressed', 'true'),
    )
  })

  it('bouton du niveau actif aria-pressed=true', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('pl-btn-1')).toHaveAttribute('aria-pressed', 'true'),
    )
    expect(screen.getByTestId('pl-btn-2')).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByTestId('pl-btn-3')).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByTestId('pl-btn-4')).toHaveAttribute('aria-pressed', 'false')
  })

  it('sélecteur présent avec 4 boutons 1-4', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('paranoia-selector')).toBeInTheDocument())
    expect(screen.getByTestId('pl-btn-1')).toBeInTheDocument()
    expect(screen.getByTestId('pl-btn-2')).toBeInTheDocument()
    expect(screen.getByTestId('pl-btn-3')).toBeInTheDocument()
    expect(screen.getByTestId('pl-btn-4')).toBeInTheDocument()
  })
})

// ── Preview diff ──────────────────────────────────────────────────────────────

describe('RuleLab — preview diff', () => {
  it('aucune modification → "Aucune modification" dans le diff', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('preview-diff')).toBeInTheDocument(),
    )
    expect(screen.queryByTestId('diff-pl')).not.toBeInTheDocument()
  })

  it('clic sur niveau 2 → preview diff "paranoia_level : 1 → 2"', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('pl-btn-2')).toBeInTheDocument())
    await user.click(screen.getByTestId('pl-btn-2'))
    expect(screen.getByTestId('diff-pl')).toBeInTheDocument()
    expect(screen.getByTestId('diff-pl').textContent).toContain('1')
    expect(screen.getByTestId('diff-pl').textContent).toContain('2')
  })

  it('exclusion ajoutée dans l\'éditeur → diff exclusions-ajoutées visible', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('exclusion-editor')).toBeInTheDocument())
    await user.type(screen.getByTestId('exclusion-editor'), '930110')
    expect(screen.getByTestId('diff-excl-added')).toBeInTheDocument()
    expect(screen.getByTestId('diff-excl-added').textContent).toContain('930110')
  })

  it('indicateur niveau en attente visible si différent du courant', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('pl-btn-2')).toBeInTheDocument())
    await user.click(screen.getByTestId('pl-btn-2'))
    expect(screen.getByTestId('pl-pending-indicator')).toBeInTheDocument()
  })
})

// ── Bouton Appliquer ──────────────────────────────────────────────────────────

describe('RuleLab — bouton Appliquer', () => {
  it('bouton désactivé si aucune modification en attente', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('apply-btn')).toBeInTheDocument())
    expect(screen.getByTestId('apply-btn')).toBeDisabled()
  })

  it('bouton désactivé si run en vol (activeRuns > 0)', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusWithRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('apply-btn')).toBeInTheDocument())
    expect(screen.getByTestId('apply-btn')).toBeDisabled()
  })

  it('bouton désactivé si TUNING_UNCERTAIN', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusTuningUncertain,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('apply-btn')).toBeInTheDocument())
    expect(screen.getByTestId('apply-btn')).toBeDisabled()
  })

  it('bouton actif si modification en attente et aucun run', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('pl-btn-2')).toBeInTheDocument())
    await user.click(screen.getByTestId('pl-btn-2'))
    expect(screen.getByTestId('apply-btn')).not.toBeDisabled()
  })

  it('bouton Appliquer disponible après erreur (retry possible)', async () => {
    const fetchMock = vi.fn()
      .mockImplementationOnce((url: string) => {
        if (url.includes('/api/waf/config/snapshots')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(emptySnapshots) })
        }
        if (url.includes('/api/resets/status')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(statusNoRun) })
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve(wafConfig) })
      })
      .mockImplementation((url: string) => {
        if (url.includes('/api/waf/config') && !url.includes('snapshots')) {
          if (url === '/api/waf/config') return Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({ detail: 'WAF error' }) })
        }
        if (url.includes('/api/waf/config/snapshots')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(emptySnapshots) })
        }
        if (url.includes('/api/resets/status')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(statusNoRun) })
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve(wafConfig) })
      })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('pl-btn-2')).toBeInTheDocument())
    await user.click(screen.getByTestId('pl-btn-2'))
    await user.click(screen.getByTestId('apply-btn'))
    // Après erreur, bouton reste disponible pour retry
    await waitFor(() => expect(screen.getByTestId('apply-btn')).toBeInTheDocument())
  })

  it('POST /api/waf/config appelé avec paranoia_level au clic Appliquer', async () => {
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/waf/config/snapshots')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve(emptySnapshots) })
      }
      if (url.includes('/api/resets/status')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve(statusNoRun) })
      }
      if (init?.method === 'POST' && url.includes('/api/waf/config')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true, op_id: 'op-new' }) })
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve(wafConfig) })
    })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('pl-btn-2')).toBeInTheDocument())
    await user.click(screen.getByTestId('pl-btn-2'))
    await user.click(screen.getByTestId('apply-btn'))

    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(
        ([url, init]: [string, RequestInit]) =>
          url.includes('/api/waf/config') && !url.includes('snapshots') && init?.method === 'POST',
      )
      expect(postCall).toBeDefined()
      const body = JSON.parse(postCall[1].body as string)
      expect(body.params.paranoia_level).toBe(2)
    })
  })
})

// ── Bannières de blocage ──────────────────────────────────────────────────────

describe('RuleLab — bannières de blocage', () => {
  it('bannière TUNING_UNCERTAIN visible si status=tuning_uncertain', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusTuningUncertain,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('tuning-uncertain-banner')).toBeInTheDocument(),
    )
  })

  it('bannière run actif visible si activeRuns > 0', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusWithRun,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('run-blocked-banner')).toBeInTheDocument(),
    )
  })

  it('aucune bannière si état normal', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('paranoia-selector')).toBeInTheDocument())
    expect(screen.queryByTestId('tuning-uncertain-banner')).not.toBeInTheDocument()
    expect(screen.queryByTestId('run-blocked-banner')).not.toBeInTheDocument()
  })
})

// ── Snapshots ─────────────────────────────────────────────────────────────────

describe('RuleLab — snapshots', () => {
  it('aucun snapshot → message explicite', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('no-snapshots')).toBeInTheDocument())
  })

  it('snapshot présent → affiché avec before/after', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': snapshotsWithOne,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('snapshot-op-test-01')).toBeInTheDocument(),
    )
  })

  it('snapshot liste : levels before/after visibles', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': snapshotsWithOne,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() =>
      expect(screen.getByTestId('snapshot-op-test-01')).toBeInTheDocument(),
    )
    // "1" et "2" doivent être visibles dans la ligne du snapshot
    const snap = screen.getByTestId('snapshot-op-test-01')
    expect(snap.textContent).toContain('1')
    expect(snap.textContent).toContain('2')
  })
})

// ── Rollback ──────────────────────────────────────────────────────────────────

describe('RuleLab — rollback', () => {
  it('bouton Rollback visible si snapshot présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': snapshotsWithOne,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('rollback-btn')).toBeInTheDocument())
  })

  it('clic Rollback → confirmation visible', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': snapshotsWithOne,
      '/api/resets/status': statusNoRun,
    })
    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('rollback-btn')).toBeInTheDocument())
    await user.click(screen.getByTestId('rollback-btn'))
    expect(screen.getByTestId('rollback-confirm')).toBeInTheDocument()
    expect(screen.getByTestId('rollback-confirm-btn')).toBeInTheDocument()
    expect(screen.getByTestId('rollback-cancel-btn')).toBeInTheDocument()
  })

  it('annuler rollback → confirmation disparaît', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': snapshotsWithOne,
      '/api/resets/status': statusNoRun,
    })
    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('rollback-btn')).toBeInTheDocument())
    await user.click(screen.getByTestId('rollback-btn'))
    await user.click(screen.getByTestId('rollback-cancel-btn'))
    expect(screen.queryByTestId('rollback-confirm')).not.toBeInTheDocument()
    expect(screen.getByTestId('rollback-btn')).toBeInTheDocument()
  })

  it('confirmer rollback → POST /api/waf/rollback appelé', async () => {
    const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url.includes('/api/waf/config/snapshots')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve(snapshotsWithOne) })
      }
      if (url.includes('/api/resets/status')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve(statusNoRun) })
      }
      if (url.includes('/api/waf/rollback') && init?.method === 'POST') {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true, rollback_op_id: 'rb-01' }) })
      }
      return Promise.resolve({ ok: true, json: () => Promise.resolve(wafConfig) })
    })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('rollback-btn')).toBeInTheDocument())
    await user.click(screen.getByTestId('rollback-btn'))
    await user.click(screen.getByTestId('rollback-confirm-btn'))

    await waitFor(() => {
      const rollbackCall = fetchMock.mock.calls.find(
        ([url, init]: [string, RequestInit]) =>
          url.includes('/api/waf/rollback') && init?.method === 'POST',
      )
      expect(rollbackCall).toBeDefined()
    })
  })

  it('bouton Rollback désactivé si run en vol', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': snapshotsWithOne,
      '/api/resets/status': statusWithRun,
    })
    renderRuleLab()
    await waitFor(() => expect(screen.getByTestId('rollback-btn')).toBeInTheDocument())
    expect(screen.getByTestId('rollback-btn')).toBeDisabled()
  })
})

// ── FR/EN libellés ────────────────────────────────────────────────────────────

describe('RuleLab — i18n FR/EN', () => {
  it('FR : libellé "Atelier de règles" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('fr')
    await waitFor(() => expect(screen.getByText('Atelier de règles')).toBeInTheDocument())
  })

  it('EN : libellé "Rule Lab" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('en')
    await waitFor(() => expect(screen.getByText('Rule Lab')).toBeInTheDocument())
  })

  it('FR : "Niveau de paranoïa" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('fr')
    await waitFor(() =>
      expect(screen.getByText('Niveau de paranoïa')).toBeInTheDocument(),
    )
  })

  it('EN : "Paranoia level" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('en')
    await waitFor(() =>
      expect(screen.getByText('Paranoia level')).toBeInTheDocument(),
    )
  })

  it('FR : bouton "Appliquer" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('fr')
    await waitFor(() => expect(screen.getByTestId('apply-btn')).toHaveTextContent('Appliquer'))
  })

  it('EN : bouton "Apply" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('en')
    await waitFor(() => expect(screen.getByTestId('apply-btn')).toHaveTextContent('Apply'))
  })

  it('FR : "Historique des snapshots" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('fr')
    await waitFor(() =>
      expect(screen.getByText('Historique des snapshots')).toBeInTheDocument(),
    )
  })

  it('EN : "Snapshot history" présent', async () => {
    mockFetchMulti({
      '/api/waf/config': wafConfig,
      '/api/waf/config/snapshots': emptySnapshots,
      '/api/resets/status': statusNoRun,
    })
    renderRuleLab('en')
    await waitFor(() =>
      expect(screen.getByText('Snapshot history')).toBeInTheDocument(),
    )
  })
})
