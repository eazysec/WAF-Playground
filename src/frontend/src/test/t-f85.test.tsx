// Tests F85 — Play with conf WAF (RuleLab)
//
// Phase A : panneau "Config effective" avec indicateur in_sync
// Phase B : textarea custom_fragment (z-93)
// Phase C : select audit_engine (Off / RelevantOnly / On)

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import RuleLab from '@/routes/RuleLab'

// ── Fixtures API ──────────────────────────────────────────────────────────────

const wafConfig = {
  paranoia_level: 1,
  rule_engine: 'blocking',
  inbound_anomaly_threshold: 5,
  exclusions: [],
  crs_version: '4.9.0',
  engine: 'Go (libcoraza)',
  custom_fragment: null,
  audit_engine: 'Off',
}

const wafConfigEffectiveInSync = {
  config: wafConfig,
  ack: { applied_at: '2027-01-01T00:00:00Z', in_sync: true },
}

const wafConfigEffectiveOutOfSync = {
  config: wafConfig,
  ack: { applied_at: '2027-01-01T00:00:00Z', in_sync: false },
}

const wafSnapshots: unknown[] = []

const resetStatus = { status: 'healthy', activeRuns: 0 }

// Mock fetch qui route selon l'URL
function mockFetch(overrides: Record<string, unknown> = {}) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      const path = url.split('?')[0]
      let data: unknown
      if (overrides[path] !== undefined) {
        data = overrides[path]
      } else if (path === '/api/waf/config') {
        data = wafConfig
      } else if (path === '/api/waf/config/effective') {
        data = wafConfigEffectiveInSync
      } else if (path === '/api/waf/config/snapshots') {
        data = wafSnapshots
      } else if (path === '/api/resets/status') {
        data = resetStatus
      } else {
        data = {}
      }
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve(data),
        text: () => Promise.resolve(''),
      })
    }),
  )
}

function renderRuleLab() {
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
  vi.restoreAllMocks()
})

// ── Tests Phase A ─────────────────────────────────────────────────────────────

describe('RuleLab F85 — Phase A : config effective', () => {
  it('affiche le panneau de config effective quand in_sync=true', async () => {
    mockFetch()
    renderRuleLab()
    await waitFor(() => {
      expect(screen.getByTestId('effective-config-panel')).toBeTruthy()
    })
    expect(screen.getByTestId('effective-in-sync')).toBeTruthy()
  })

  it('affiche "out of sync" quand le fetch retourne in_sync=false', async () => {
    mockFetch({ '/api/waf/config/effective': wafConfigEffectiveOutOfSync })
    renderRuleLab()
    await waitFor(() => {
      expect(screen.getByTestId('effective-out-of-sync')).toBeTruthy()
    })
  })

  it('affiche "unknown" quand applied_at est null', async () => {
    mockFetch({
      '/api/waf/config/effective': {
        config: wafConfig,
        ack: { applied_at: null, in_sync: false },
      },
    })
    renderRuleLab()
    await waitFor(() => {
      expect(screen.getByTestId('effective-unknown')).toBeTruthy()
    })
  })
})

// ── Tests Phase B ─────────────────────────────────────────────────────────────

describe('RuleLab F85 — Phase B : custom_fragment', () => {
  it('affiche la textarea custom_fragment', async () => {
    mockFetch()
    renderRuleLab()
    await waitFor(() => {
      expect(screen.getByTestId('custom-fragment-editor')).toBeTruthy()
    })
  })

  it('la textarea a un placeholder avec exemple SecRule', async () => {
    mockFetch()
    renderRuleLab()
    await waitFor(() => {
      const ta = screen.getByTestId('custom-fragment-editor') as HTMLTextAreaElement
      expect(ta.placeholder).toMatch(/SecRule/)
    })
  })

  it('taper dans la textarea active le bouton Appliquer', async () => {
    mockFetch()
    const user = userEvent.setup()
    renderRuleLab()

    await waitFor(() => {
      expect(screen.getByTestId('custom-fragment-editor')).toBeTruthy()
    })

    const ta = screen.getByTestId('custom-fragment-editor') as HTMLTextAreaElement
    await user.click(ta)
    await user.type(ta, 'SecRule ARGS "@contains test" "id:50,phase:2,deny"')

    await waitFor(() => {
      const applyBtn = screen.getByTestId('apply-btn') as HTMLButtonElement
      expect(applyBtn.disabled).toBe(false)
    })
  })

  it('le bouton "Effacer le fragment" apparaît quand du contenu est tapé', async () => {
    mockFetch()
    const user = userEvent.setup()
    renderRuleLab()

    await waitFor(() => {
      expect(screen.getByTestId('custom-fragment-editor')).toBeTruthy()
    })

    const ta = screen.getByTestId('custom-fragment-editor') as HTMLTextAreaElement
    await user.click(ta)
    await user.type(ta, 'SecRule ARGS "@rx ." "id:51,phase:2,pass"')

    await waitFor(() => {
      expect(screen.getByTestId('clear-fragment-btn')).toBeTruthy()
    })
  })
})

// ── Tests Phase C ─────────────────────────────────────────────────────────────

describe('RuleLab F85 — Phase C : audit_engine', () => {
  it('affiche le select audit_engine', async () => {
    mockFetch()
    renderRuleLab()
    await waitFor(() => {
      expect(screen.getByTestId('audit-engine-select')).toBeTruthy()
    })
  })

  it('le select a exactement 3 options (Off, RelevantOnly, On)', async () => {
    mockFetch()
    renderRuleLab()
    await waitFor(() => {
      const sel = screen.getByTestId('audit-engine-select') as HTMLSelectElement
      expect(sel.options.length).toBe(3)
    })
  })

  it('les options ont les valeurs Off, RelevantOnly, On', async () => {
    mockFetch()
    renderRuleLab()
    await waitFor(() => {
      const sel = screen.getByTestId('audit-engine-select') as HTMLSelectElement
      const values = Array.from(sel.options).map((o) => o.value)
      expect(values).toContain('Off')
      expect(values).toContain('RelevantOnly')
      expect(values).toContain('On')
    })
  })

  it('changer le select active le bouton Appliquer', async () => {
    mockFetch()
    const user = userEvent.setup()
    renderRuleLab()

    await waitFor(() => {
      expect(screen.getByTestId('audit-engine-select')).toBeTruthy()
    })

    const sel = screen.getByTestId('audit-engine-select')
    await user.selectOptions(sel, 'On')

    await waitFor(() => {
      const applyBtn = screen.getByTestId('apply-btn') as HTMLButtonElement
      expect(applyBtn.disabled).toBe(false)
    })
  })
})
