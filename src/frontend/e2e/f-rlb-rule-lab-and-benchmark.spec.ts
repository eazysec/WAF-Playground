/**
 * Tests Playwright E2E — F-RLB-02 / F-RLB-03 / F-RLB-04
 *
 * Critères couverts :
 *
 * F-RLB-02 — audit_engine explications
 *   G-RLB-02-01 : sélection "Off"          → description mode Off visible
 *   G-RLB-02-02 : sélection "RelevantOnly" → description mode RelevantOnly visible
 *   G-RLB-02-03 : sélection "On"           → description mode On visible
 *   G-RLB-02-04 : changement audit_engine  → avertissement hétérogène visible
 *   G-RLB-02-05 : sans changement          → avertissement hétérogène absent
 *
 * F-RLB-03 — liens Rule Lab → HTTP Playground
 *   G-RLB-03-01 : lien Playground présent sous exclusions
 *   G-RLB-03-02 : lien Playground pointe vers /investigation?tab=playground
 *
 * F-RLB-04 — config comparée dans Benchmark comparaison libre
 *   G-RLB-04-01 : section config-diff présente en mode ?run_a=&run_b=
 *   G-RLB-04-02 : exclusionsAdded affichées (≥1 entrée dans API)
 *   G-RLB-04-03 : paranoiaLevel affiché (diff A ≠ B dans API)
 *   G-RLB-04-04 : message "configurations identiques" si aucune diff
 *
 * Prérequis :
 *   G-RLB-04-01/02/03 : ≥ 2 runs COMPLETED. Les tests gracefully skip sinon.
 *   Les tests F-RLB-02/03 ne nécessitent qu'une instance de l'application.
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ────────────────────────────────────────────────────────────────────

async function getReports(page: Page): Promise<Array<Record<string, unknown>>> {
  const res = await page.request.get('/api/reports?limit=100')
  if (!res.ok()) return []
  const data = await res.json()
  // /api/reports ne retourne que des runs terminés — pas de champ status dans les items.
  // Tous les items sont des runs COMPLETED (ils ont un champ completedAt).
  return (data.items ?? []) as Array<Record<string, unknown>>
}

async function getCompare(
  page: Page,
  runA: string,
  runB: string,
): Promise<Record<string, unknown> | null> {
  const res = await page.request.get(`/api/runs/${runA}/compare/${runB}`)
  if (!res.ok()) return null
  return await res.json()
}

async function goToRuleLab(page: Page) {
  await page.goto('/rule-lab')
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForTimeout(500)
}

// ── F-RLB-02 : texte par mode audit_engine ────────────────────────────────────

test('G-RLB-02-01 — audit_engine Off → description mode Off visible', async ({ page }) => {
  await goToRuleLab(page)

  const select = page.locator('select[name="audit_engine"], select').filter({ hasText: /Off|RelevantOnly|On/ }).first()
  if (!(await select.isVisible())) {
    test.skip(true, 'Sélecteur audit_engine introuvable — Rule Lab non disponible')
  }

  await select.selectOption('Off')
  const desc = page.getByTestId('audit-engine-mode-desc')
  await expect(desc).toBeVisible({ timeout: 3_000 })
  const text = await desc.textContent()
  // La description Off mentionne l'absence de journal
  expect(text?.toLowerCase()).toMatch(/aucune transaction|no transaction/)
})

test('G-RLB-02-02 — audit_engine RelevantOnly → description mode RelevantOnly visible', async ({ page }) => {
  await goToRuleLab(page)

  const select = page.locator('select[name="audit_engine"], select').filter({ hasText: /Off|RelevantOnly|On/ }).first()
  if (!(await select.isVisible())) {
    test.skip(true, 'Sélecteur audit_engine introuvable')
  }

  await select.selectOption('RelevantOnly')
  const desc = page.getByTestId('audit-engine-mode-desc')
  await expect(desc).toBeVisible({ timeout: 3_000 })
  const text = await desc.textContent()
  // La description RelevantOnly mentionne les critères natifs
  expect(text?.toLowerCase()).toMatch(/pertinentes|pertinent|relevant/)
})

test('G-RLB-02-03 — audit_engine On → description mode On visible', async ({ page }) => {
  await goToRuleLab(page)

  const select = page.locator('select[name="audit_engine"], select').filter({ hasText: /Off|RelevantOnly|On/ }).first()
  if (!(await select.isVisible())) {
    test.skip(true, 'Sélecteur audit_engine introuvable')
  }

  await select.selectOption('On')
  const desc = page.getByTestId('audit-engine-mode-desc')
  await expect(desc).toBeVisible({ timeout: 3_000 })
  const text = await desc.textContent()
  // La description On mentionne "toutes les transactions"
  expect(text?.toLowerCase()).toMatch(/toutes|all transaction/)
})

test('G-RLB-02-04 — changement audit_engine → avertissement hétérogène visible', async ({ page }) => {
  await goToRuleLab(page)

  const select = page.locator('select[name="audit_engine"], select').filter({ hasText: /Off|RelevantOnly|On/ }).first()
  if (!(await select.isVisible())) {
    test.skip(true, 'Sélecteur audit_engine introuvable')
  }

  // Prendre la valeur courante et changer vers une autre
  const current = await select.inputValue()
  const newValue = current === 'Off' ? 'On' : 'Off'
  await select.selectOption(newValue)

  const warning = page.getByTestId('audit-engine-hetero-warning')
  await expect(warning).toBeVisible({ timeout: 3_000 })
})

test('G-RLB-02-05 — sans changement audio_engine → avertissement hétérogène absent', async ({ page }) => {
  await goToRuleLab(page)

  // N'effectue aucun changement sur le sélecteur audit_engine
  const warning = page.getByTestId('audit-engine-hetero-warning')
  // L'avertissement ne doit pas être présent au chargement initial
  await expect(warning).not.toBeVisible({ timeout: 3_000 })
})

// ── F-RLB-03 : liens Rule Lab → HTTP Playground ───────────────────────────────

test('G-RLB-03-01 — lien Playground présent sous exclusions', async ({ page }) => {
  await goToRuleLab(page)

  const link = page.getByTestId('exclusions-playground-link')
  await expect(link).toBeVisible({ timeout: 5_000 })
})

test('G-RLB-03-02 — lien Playground pointe vers /investigation?tab=playground', async ({ page }) => {
  await goToRuleLab(page)

  const link = page.getByTestId('exclusions-playground-link')
  await expect(link).toBeVisible({ timeout: 5_000 })
  const href = await link.getAttribute('href')
  expect(href).toBe('/investigation?tab=playground')
})

// ── F-RLB-04 : config comparée dans Benchmark comparaison libre ───────────────

test('G-RLB-04-01 — section config-diff présente en mode ?run_a=&run_b=', async ({ page }) => {
  const items = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Moins de 2 runs disponibles dans les rapports')
  }
  const idA = items[0].runId as string
  const idB = items[1].runId as string

  await page.goto(`/benchmark?run_a=${idA}&run_b=${idB}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForTimeout(1500)

  const configDiff = page.getByTestId('free-compare-config-diff')
  await expect(configDiff).toBeVisible({ timeout: 5_000 })
})

test('G-RLB-04-02 — exclusionsAdded affichées quand API retourne des exclusions', async ({ page }) => {
  const items = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Moins de 2 runs disponibles dans les rapports')
  }

  // Chercher une paire dont le compare retourne exclusionsAdded non vide (plafonné à 20 items)
  const slice = items.slice(0, 20)
  let idA: string | null = null
  let idB: string | null = null
  for (let i = 0; i < slice.length - 1 && !idA; i++) {
    for (let j = i + 1; j < slice.length && !idA; j++) {
      const a = slice[i].runId as string
      const b = slice[j].runId as string
      const cmp = await getCompare(page, a, b)
      const added = ((cmp?.configDiff as Record<string, unknown> | undefined)?.exclusionsAdded ?? []) as string[]
      if (added.length > 0) {
        idA = a
        idB = b
      }
    }
  }

  if (!idA) {
    test.skip(true, 'Aucune paire avec exclusionsAdded disponible')
  }

  await page.goto(`/benchmark?run_a=${idA}&run_b=${idB}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForTimeout(1500)

  const list = page.getByTestId('config-diff-exclusions-added')
  await expect(list).toBeVisible({ timeout: 5_000 })
  const items2 = await list.locator('li').all()
  expect(items2.length).toBeGreaterThan(0)
})

test('G-RLB-04-03 — paranoiaLevel affiché quand les runs ont des niveaux distincts', async ({ page }) => {
  const items = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Moins de 2 runs disponibles dans les rapports')
  }

  // Chercher une paire dont les paranoiaLevel diffèrent (plafonné à 20 items)
  const slice = items.slice(0, 20)
  let idA: string | null = null
  let idB: string | null = null
  for (let i = 0; i < slice.length - 1 && !idA; i++) {
    for (let j = i + 1; j < slice.length && !idA; j++) {
      const a = slice[i].runId as string
      const b = slice[j].runId as string
      const cmp = await getCompare(page, a, b)
      const cd = cmp?.configDiff as Record<string, unknown> | undefined
      const pl = cd?.paranoia_level as { a: number | null; b: number | null } | undefined
      if (pl && pl.a !== pl.b) {
        idA = a
        idB = b
      }
    }
  }

  if (!idA) {
    test.skip(true, 'Aucune paire avec paranoiaLevel différents disponible')
  }

  await page.goto(`/benchmark?run_a=${idA}&run_b=${idB}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForTimeout(1500)

  await expect(page.getByTestId('config-diff-paranoia-a')).toBeVisible({ timeout: 5_000 })
  await expect(page.getByTestId('config-diff-paranoia-b')).toBeVisible({ timeout: 5_000 })
})

test('G-RLB-04-04 — message "configurations identiques" si aucune diff', async ({ page }) => {
  const items = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Moins de 2 runs disponibles dans les rapports')
  }

  // Chercher une paire sans diff de config (plafonné à 20 items)
  const slice = items.slice(0, 20)
  let idA: string | null = null
  let idB: string | null = null
  for (let i = 0; i < slice.length - 1 && !idA; i++) {
    for (let j = i + 1; j < slice.length && !idA; j++) {
      const a = slice[i].runId as string
      const b = slice[j].runId as string
      const cmp = await getCompare(page, a, b)
      const cd = cmp?.configDiff as Record<string, unknown> | undefined
      const pl = cd?.paranoia_level as { a: number | null; b: number | null } | undefined
      const added = ((cd?.exclusionsAdded ?? []) as string[]).length
      const removed = ((cd?.exclusionsRemoved ?? []) as string[]).length
      const noPl = !pl || pl.a === pl.b
      if (noPl && added === 0 && removed === 0) {
        idA = a
        idB = b
      }
    }
  }

  if (!idA) {
    test.skip(true, 'Aucune paire sans diff de config disponible')
  }

  await page.goto(`/benchmark?run_a=${idA}&run_b=${idB}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForTimeout(1500)

  const configDiff = page.getByTestId('free-compare-config-diff')
  await expect(configDiff).toBeVisible({ timeout: 5_000 })
  // Le message "configurations identiques" est présent
  const text = await configDiff.textContent()
  expect(text?.toLowerCase()).toMatch(/identiques|identical/)
})
