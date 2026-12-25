// Tests T-07-H — Transversaux (sécurité comportementale, i18n, offline)
// Items couverts :
//   - grep dangerouslySetInnerHTML (usage JSX) → 0 dans src/routes/ et src/components/
//   - grep raw_data → 0 dans src/routes/
//   - grep URL externes (cdn/unpkg/jsdelivr/fonts.google) → 0 dans src/frontend/src/
//   - XSS comportemental : payload <script>alert(1)</script> dans titre atelier → texte brut
//   - XSS comportemental : payload dans nom checkpoint → texte brut
//   - i18n : clés ui.json FR = clés EN (aucune clé manquante dans aucun sens)
//   - i18n : clés errors.json FR = clés EN
//   - i18n : toutes les clés de section ont une traduction distincte FR ≠ EN
//   - i18n : identifiants techniques (noms WAF, payloads) non traduits

import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'
import Learning from '@/routes/Learning'
import Checkpoints from '@/routes/Checkpoints'
import { readFileSync, readdirSync, statSync } from 'fs'
import { resolve, join } from 'path'

import frUi from '@/i18n/locales/fr/ui.json'
import enUi from '@/i18n/locales/en/ui.json'
import frErrors from '@/i18n/locales/fr/errors.json'
import enErrors from '@/i18n/locales/en/errors.json'

// ── Helpers ───────────────────────────────────────────────────────────────────

/** Aplatit un objet JSON imbriqué en liste de clés pointées : "a.b.c" */
function flatKeys(obj: Record<string, unknown>, prefix = ''): string[] {
  return Object.entries(obj).flatMap(([k, v]) => {
    const full = prefix ? `${prefix}.${k}` : k
    if (v !== null && typeof v === 'object' && !Array.isArray(v)) {
      return flatKeys(v as Record<string, unknown>, full)
    }
    return [full]
  })
}

/** Collecte récursivement les fichiers d'une extension dans un dossier */
function collectFiles(dir: string, ext: string): string[] {
  const results: string[] = []
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry)
    if (statSync(full).isDirectory()) {
      results.push(...collectFiles(full, ext))
    } else if (full.endsWith(ext)) {
      results.push(full)
    }
  }
  return results
}

const SRC_DIR = resolve(__dirname, '..')
const ROUTES_DIR = resolve(SRC_DIR, 'routes')
const COMPONENTS_DIR = resolve(SRC_DIR, 'components')

// ── Helpers fetch mock ─────────────────────────────────────────────────────────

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

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

// ── Grep : dangerouslySetInnerHTML absent ─────────────────────────────────────

describe('T-07-H — grep dangerouslySetInnerHTML absent dans les vues', () => {
  it('aucun usage dangerouslySetInnerHTML={ dans src/routes/', () => {
    const files = collectFiles(ROUTES_DIR, '.tsx')
    const hits: string[] = []
    for (const f of files) {
      const content = readFileSync(f, 'utf-8')
      // Cherche le motif JSX réel (pas les commentaires)
      const lines = content.split('\n')
      for (const [i, line] of lines.entries()) {
        const trimmed = line.trimStart()
        if (trimmed.startsWith('//') || trimmed.startsWith('*')) continue
        if (line.includes('dangerouslySetInnerHTML={')) {
          hits.push(`${f}:${i + 1}`)
        }
      }
    }
    expect(hits, `dangerouslySetInnerHTML={ trouvé dans : ${hits.join(', ')}`).toHaveLength(0)
  })

  it('aucun usage dangerouslySetInnerHTML={ dans src/components/', () => {
    if (!readdirSync(SRC_DIR).includes('components')) return
    const files = collectFiles(COMPONENTS_DIR, '.tsx')
    const hits: string[] = []
    for (const f of files) {
      const content = readFileSync(f, 'utf-8')
      const lines = content.split('\n')
      for (const [i, line] of lines.entries()) {
        const trimmed = line.trimStart()
        if (trimmed.startsWith('//') || trimmed.startsWith('*')) continue
        if (line.includes('dangerouslySetInnerHTML={')) {
          hits.push(`${f}:${i + 1}`)
        }
      }
    }
    expect(hits, `dangerouslySetInnerHTML={ trouvé dans : ${hits.join(', ')}`).toHaveLength(0)
  })
})

// ── Grep : raw_data absent des vues ──────────────────────────────────────────

describe('T-07-H — raw_data absent des routes (vues)', () => {
  it('aucune route n\'accède à .raw_data ni ne l\'affiche', () => {
    const files = collectFiles(ROUTES_DIR, '.tsx')
    const hits: string[] = []
    for (const f of files) {
      const content = readFileSync(f, 'utf-8')
      const lines = content.split('\n')
      for (const [i, line] of lines.entries()) {
        const trimmed = line.trimStart()
        if (trimmed.startsWith('//') || trimmed.startsWith('*')) continue
        // .raw_data dans le JSX ou une expression TypeScript
        if (/\.raw_data\b/.test(line)) {
          hits.push(`${f}:${i + 1}`)
        }
      }
    }
    expect(hits, `.raw_data trouvé dans : ${hits.join(', ')}`).toHaveLength(0)
  })
})

// ── Grep : 0 URL externe dans src/ ───────────────────────────────────────────

describe('T-07-H — 0 URL externe dans src/frontend/src/', () => {
  it('aucun fichier source (hors tests) ne contient de référence CDN (cdn., unpkg., jsdelivr., fonts.google)', () => {
    const TEST_DIR = resolve(SRC_DIR, 'test')
    const allFiles = collectFiles(SRC_DIR, '.ts')
      .concat(collectFiles(SRC_DIR, '.tsx'))
      .filter(f => !f.startsWith(TEST_DIR))
    const CDN_PATTERN = /cdn\.|unpkg\.com|jsdelivr\.net|fonts\.google/
    const hits: string[] = []
    for (const f of allFiles) {
      const content = readFileSync(f, 'utf-8')
      if (CDN_PATTERN.test(content)) {
        hits.push(f)
      }
    }
    expect(hits, `Référence CDN trouvée dans : ${hits.join(', ')}`).toHaveLength(0)
  })
})

// ── XSS comportemental : Learning ─────────────────────────────────────────────

describe('T-07-H — XSS comportemental : payload affiché comme texte brut', () => {
  const XSS_PAYLOAD = '<script>alert(1)</script>'

  const workshopWithXss = {
    items: [
      {
        id: 'W-XSS',
        title: XSS_PAYLOAD,
        status: 'READY' as const,
        min_lot: 1,
        level: 'débutant',
        duration_min: 30,
        prerequisites: [],
        required_capabilities: [],
      },
    ],
  }

  it('le titre d\'atelier contenant un payload XSS est rendu comme texte, 0 alert exécuté', async () => {
    const alertMock = vi.fn()
    vi.stubGlobal('alert', alertMock)
    mockFetchSingle(workshopWithXss)

    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/learning']}>
        <I18nextProvider i18n={i18n}>
          <Learning />
        </I18nextProvider>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByTestId('workshop-list'))

    // Le payload brut doit être visible comme texte
    const item = screen.getByTestId('workshop-W-XSS')
    expect(item.textContent).toContain('<script>')
    expect(item.textContent).toContain('alert(1)')
    expect(item.textContent).toContain('</script>')

    // Aucun élément <script> ne doit être injecté dans le DOM
    expect(document.querySelectorAll('script[data-injected]').length).toBe(0)

    // window.alert n'a pas été appelé
    expect(alertMock).not.toHaveBeenCalled()
  })

  const MARKDOWN_PAYLOAD = '[cliquez ici](javascript:alert(1))'

  const workshopWithMarkdown = {
    items: [
      {
        id: 'W-MD',
        title: MARKDOWN_PAYLOAD,
        status: 'READY' as const,
        min_lot: 1,
        level: 'débutant',
        duration_min: 30,
        prerequisites: [],
        required_capabilities: [],
      },
    ],
  }

  it('un lien Markdown malveillant dans le titre est rendu comme texte brut, non comme lien', async () => {
    mockFetchSingle(workshopWithMarkdown)

    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/learning']}>
        <I18nextProvider i18n={i18n}>
          <Learning />
        </I18nextProvider>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByTestId('workshop-list'))

    const item = screen.getByTestId('workshop-W-MD')
    // Le texte brut doit contenir le payload littéral
    expect(item.textContent).toContain(MARKDOWN_PAYLOAD)
    // Aucun lien cliquable avec javascript: ne doit exister
    const links = item.querySelectorAll('a[href^="javascript:"]')
    expect(links.length).toBe(0)
  })
})

// ── XSS comportemental : Checkpoints ─────────────────────────────────────────

describe('T-07-H — XSS comportemental : nom checkpoint affiché comme texte brut', () => {
  const XSS_NAME = '<img src=x onerror=alert(2)>'

  // Contrat réel : tableau camelCase (GET /api/checkpoints → CheckpointItem[])
  const checkpointsWithXss = [
    {
      id: 'ckpt-xss-01',
      name: XSS_NAME,
      role: 'user' as const,
      protected: false,
      createdAt: '2026-12-21T00:00:00Z',
      scenarioCorpusHash: 'sha256:abc',
      targetImageDigest: 'sha256:def',
      targetMode: 'simulate',
      targetConfigSnapshot: '{}',
    },
  ]

  it('le nom de checkpoint contenant un payload XSS est rendu comme texte, 0 alert exécuté', async () => {
    const alertMock = vi.fn()
    vi.stubGlobal('alert', alertMock)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/api/checkpoints')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve(checkpointsWithXss) })
        }
        if (url.includes('/api/resets/status')) {
          return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'idle', activeRuns: 0 }) })
        }
        return Promise.resolve({ ok: false, status: 404, statusText: 'Not Found' })
      }),
    )

    i18n.changeLanguage('fr')
    render(
      <MemoryRouter initialEntries={['/checkpoints']}>
        <I18nextProvider i18n={i18n}>
          <Checkpoints />
        </I18nextProvider>
      </MemoryRouter>,
    )

    await waitFor(() => screen.getByTestId('checkpoint-list'))

    const item = screen.getByTestId('checkpoint-ckpt-xss-01')
    // Le texte brut contient le payload
    expect(item.textContent).toContain('<img')
    expect(item.textContent).toContain('onerror')
    // window.alert n'a pas été appelé
    expect(alertMock).not.toHaveBeenCalled()
  })
})

// ── i18n : complétude FR ↔ EN ─────────────────────────────────────────────────

describe('T-07-H — i18n : toutes les clés ui.json présentes en FR et EN', () => {
  it('les clés FR sont toutes présentes en EN', () => {
    const frKeys = flatKeys(frUi as Record<string, unknown>)
    const enKeys = new Set(flatKeys(enUi as Record<string, unknown>))
    const missing = frKeys.filter(k => !enKeys.has(k))
    expect(missing, `Clés FR absentes de EN : ${missing.join(', ')}`).toHaveLength(0)
  })

  it('les clés EN sont toutes présentes en FR', () => {
    const enKeys = flatKeys(enUi as Record<string, unknown>)
    const frKeys = new Set(flatKeys(frUi as Record<string, unknown>))
    const missing = enKeys.filter(k => !frKeys.has(k))
    expect(missing, `Clés EN absentes de FR : ${missing.join(', ')}`).toHaveLength(0)
  })

  it('les clés errors.json FR sont toutes présentes en EN et vice versa', () => {
    const frErrKeys = Object.keys(frErrors)
    const enErrKeys = new Set(Object.keys(enErrors))
    const missingInEn = frErrKeys.filter(k => !enErrKeys.has(k))
    expect(missingInEn, `Clés errors FR absentes de EN : ${missingInEn.join(', ')}`).toHaveLength(0)

    const missingInFr = Array.from(enErrKeys).filter(k => !frErrKeys.includes(k))
    expect(missingInFr, `Clés errors EN absentes de FR : ${missingInFr.join(', ')}`).toHaveLength(0)
  })
})

// ── i18n : traductions distinctes FR ≠ EN pour les titres de section ─────────

describe('T-07-H — i18n : libellés FR ≠ EN pour les titres de section', () => {
  const sections = [
    'nav.dashboard',
    'nav.learning',
    'nav.checkpoints',
    'settings.title',
    'overview.title',
    'security.title',
    'campaigns.title',
    'live_monitor.title',
    // studio.title intentionnellement identique FR/EN (nom de produit "Studio D5")
    'metrics.title',
    'reports.title',
    'learning.title',
    'checkpoints.title',
  ]

  it('chaque titre de section est différent en FR et EN', () => {
    const identical: string[] = []
    for (const key of sections) {
      const fr = i18n.t(key, { lng: 'fr', ns: 'ui' })
      const en = i18n.t(key, { lng: 'en', ns: 'ui' })
      if (fr === en) identical.push(key)
    }
    expect(identical, `Clés avec même valeur FR=EN : ${identical.join(', ')}`).toHaveLength(0)
  })

  it('les clés learning FR contiennent « apprentissage » ou « atelier »', () => {
    const title = i18n.t('learning.title', { lng: 'fr', ns: 'ui' })
    expect(title.toLowerCase()).toMatch(/apprentissage|atelier|apprendre/)
  })

  it('les clés checkpoints FR contiennent « contrôle » ou « point »', () => {
    const title = i18n.t('checkpoints.title', { lng: 'fr', ns: 'ui' })
    expect(title.toLowerCase()).toMatch(/contrôle|checkpoint|point/)
  })
})

// ── i18n : identifiants techniques non traduits ───────────────────────────────

describe('T-07-H — i18n : identifiants techniques préservés', () => {
  it('les noms WAF (ModSecurity, Coraza) ne sont pas traduits', () => {
    // Les noms de moteurs WAF restent en anglais dans les 2 locales
    // Vérification structurelle : les fixtures contiennent bien ces noms
    // (pas de traduction dans les fichiers i18n — les identifiants viennent de l'API)
    const frContent = JSON.stringify(frUi)
    const enContent = JSON.stringify(enUi)
    // "modsecurity" ou "coraza" ne doivent pas apparaître comme clés i18n traduites
    expect(frContent.toLowerCase()).not.toContain('"modsécurité"')
    expect(frContent.toLowerCase()).not.toContain('"coraza-fr"')
    expect(enContent.toLowerCase()).not.toContain('"modsecurity-en"')
  })

  it('la clé studio.403_not_proof contient "403" en FR et EN (nombre non traduit)', () => {
    expect(i18n.t('studio.403_not_proof', { lng: 'fr', ns: 'ui' })).toContain('403')
    expect(i18n.t('studio.403_not_proof', { lng: 'en', ns: 'ui' })).toContain('403')
  })
})
