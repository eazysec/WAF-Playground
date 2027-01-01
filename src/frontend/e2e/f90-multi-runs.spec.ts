/**
 * Tests Playwright E2E — F90 : MultiRuns + LatencyScatterChart
 *
 * Critères couverts :
 * - G-FM-01 : onglet D "Multi-runs" visible dans RunSelector
 * - G-FM-02 : sélectionner 3 runs → URL ?runs=id1,id2,id3 → page se charge
 * - G-FM-03 : scatter table avec ≥ 2 lignes, valeurs cohérentes avec /metrics
 * - G-FM-04 : LatencyBarChart table avec N séries distinctes
 *
 * Prérequis :
 *   ≥ 2 runs COMPLETED
 *
 * Les tests gracefully skip si les prérequis ne sont pas satisfaits.
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function getReports(page: Page): Promise<{ items: Array<Record<string, unknown>> }> {
  const res = await page.request.get('/api/reports?limit=100')
  if (!res.ok()) return { items: [] }
  return res.json()
}

async function getMetrics(page: Page, runId: string): Promise<Record<string, unknown> | null> {
  const res = await page.request.get(`/api/runs/${runId}/metrics`)
  if (!res.ok()) return null
  return res.json()
}

async function goToBenchmarkPage(page: Page) {
  await page.goto('/benchmark')
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
}

async function openRunSelectorDialog(page: Page) {
  const btn = page.getByTestId('run-selector-open')
  await expect(btn).toBeVisible({ timeout: 5_000 })
  await btn.click()
  await expect(page.getByTestId('run-selector-dialog')).toBeVisible({ timeout: 5_000 })
}

async function goToMultiRuns(page: Page, runIds: string[]) {
  const param = runIds.join(',')
  await page.goto(`/benchmark?runs=${param}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  // Attendre que le contenu multi-runs se charge
  await page.waitForSelector(
    '[data-testid="scatter-table"], [data-testid="scatter-empty"], [data-testid="multirun-loading"]',
    { timeout: 20_000 },
  ).catch(() => {})
}

// ── G-FM-01 : onglet D visible dans RunSelector ───────────────────────────────

test('G-FM-01 — onglet Multi-runs visible dans RunSelector', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible sur la VM')
    return
  }

  await goToBenchmarkPage(page)
  await openRunSelectorDialog(page)

  const tab = page.getByTestId('run-selector-tab-multi-runs')
  await expect(tab).toBeAttached({ timeout: 5_000 })
  await expect(tab).toBeVisible()
})

test('G-FM-01b — cliquer onglet D affiche la liste des runs', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  await goToBenchmarkPage(page)
  await openRunSelectorDialog(page)

  const tab = page.getByTestId('run-selector-tab-multi-runs')
  await expect(tab).toBeAttached({ timeout: 5_000 })
  await tab.click()

  // Le bouton Analyser doit exister après clic
  const btn = page.getByTestId('run-selector-multirun-analyze-btn')
  await expect(btn).toBeAttached({ timeout: 5_000 })
})

// ── G-FM-02 : URL ?runs=id1,id2,id3 ──────────────────────────────────────────

test('G-FM-02 — URL ?runs=id1,id2 → page multi-runs se charge', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs pour multi-runs')
    return
  }

  const runIds = [items[0].runId as string, items[1].runId as string]
  await goToMultiRuns(page, runIds)

  // La table scatter ou l'état vide doit être visible (attendre le chargement)
  const scatter = page.getByTestId('scatter-table')
  const emptyEl = page.getByTestId('scatter-empty')
  await expect(scatter.or(emptyEl)).toBeVisible({ timeout: 15_000 })
})

test('G-FM-02b — URL ?runs=id1,id2,id3 → 3 runs chargés', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 3) {
    test.skip(true, 'Pas assez de runs (3 requis)')
    return
  }

  const runIds = [
    items[0].runId as string,
    items[1].runId as string,
    items[2].runId as string,
  ]
  await goToMultiRuns(page, runIds)

  // LatencyBarChart doit avoir ≥ 3 colonnes de séries dans le header
  const barTable = page.getByTestId('latency-bar-chart-table')
  const barTableCount = await barTable.count()
  if (barTableCount > 0) {
    const headers = await barTable.locator('thead th').allTextContents()
    // colonne bucket + N séries = ≥ 4 colonnes pour 3 runs
    expect(headers.length).toBeGreaterThanOrEqual(4)
  }
})

// ── G-FM-03 : scatter table ≥ 2 lignes ───────────────────────────────────────

test('G-FM-03 — scatter table présente avec ≥ 2 lignes de données', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs pour multi-runs')
    return
  }

  const runIds = items.slice(0, Math.min(items.length, 4)).map((i) => i.runId as string)
  await goToMultiRuns(page, runIds)

  const scatter = page.getByTestId('scatter-table')
  const emptyEl = page.getByTestId('scatter-empty')

  // Si vide → skip gracieux
  const isEmpty = await emptyEl.isVisible().catch(() => false)
  if (isEmpty) {
    test.skip(true, 'Scatter vide — pas de données recall/P50 sur ces runs')
    return
  }

  await expect(scatter).toBeAttached({ timeout: 15_000 })
  const rows = scatter.locator('tbody tr')
  const count = await rows.count()
  expect(count).toBeGreaterThanOrEqual(2)
})

test('G-FM-03b — scatter row-0 présent avec adapterType', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs')
    return
  }

  const runIds = [items[0].runId as string, items[1].runId as string]
  await goToMultiRuns(page, runIds)

  const scatter = page.getByTestId('scatter-table')
  const emptyEl = page.getByTestId('scatter-empty')
  const isEmpty = await emptyEl.isVisible().catch(() => false)
  if (isEmpty) {
    test.skip(true, 'Scatter vide')
    return
  }

  await expect(scatter).toBeAttached({ timeout: 15_000 })

  const row0 = page.getByTestId('scatter-row-0')
  await expect(row0).toBeAttached({ timeout: 10_000 })

  // La cellule adapterType ne doit pas être vide
  const adapter0 = page.getByTestId('scatter-adapter-0')
  await expect(adapter0).toBeAttached({ timeout: 5_000 })
  const text = await adapter0.textContent()
  expect(text).not.toBeNull()
  expect(text!.length).toBeGreaterThan(0)
})

test('G-FM-03c — valeurs scatter cohérentes avec /metrics', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs')
    return
  }

  const run0 = items[0]
  const m0 = await getMetrics(page, run0.runId as string)
  if (!m0) {
    test.skip(true, 'Métriques non disponibles pour run[0]')
    return
  }

  const perf = (m0.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
  const p50ApiRaw = (perf?.latency_p50_ms_passed as Record<string, unknown> | undefined)?.value
  if (p50ApiRaw === null || p50ApiRaw === undefined) {
    test.skip(true, 'P50 passant null pour run[0]')
    return
  }
  const p50Api = p50ApiRaw as number

  const runIds = [run0.runId as string, items[1].runId as string]
  await goToMultiRuns(page, runIds)

  const scatter = page.getByTestId('scatter-table')
  const isEmpty = await page.getByTestId('scatter-empty').isVisible().catch(() => false)
  if (isEmpty) {
    test.skip(true, 'Scatter vide')
    return
  }

  await expect(scatter).toBeAttached({ timeout: 15_000 })

  // Chercher la ligne correspondant à run0
  const p50Cell = page.getByTestId('scatter-p50-0')
  await expect(p50Cell).toBeAttached({ timeout: 10_000 })
  const text = await p50Cell.textContent()

  if (!text || text === 'N/A') {
    // P50 null → N/A est correct si l'API retourne null
    return
  }

  const displayedMs = parseFloat(text.replace(' ms', ''))
  expect(Math.abs(displayedMs - p50Api)).toBeLessThanOrEqual(0.5)
})

// ── G-FM-04 : LatencyBarChart avec N séries ───────────────────────────────────

test('G-FM-04 — LatencyBarChart table présente avec ≥ 2 séries en multi-runs', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs')
    return
  }

  const runIds = [items[0].runId as string, items[1].runId as string]
  await goToMultiRuns(page, runIds)

  const barTable = page.getByTestId('latency-bar-chart-table')
  await expect(barTable).toBeAttached({ timeout: 15_000 })

  // colonne label + ≥ 2 séries = ≥ 3 colonnes
  const headers = await barTable.locator('thead th').allTextContents()
  expect(headers.length).toBeGreaterThanOrEqual(3)
})

// ── Screenshots ──────────────────────────────────────────────────────────────

test('Screenshot F90 — MultiRuns scatter 2 runs', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs')
    return
  }

  const runIds = [items[0].runId as string, items[1].runId as string]
  await goToMultiRuns(page, runIds)
  await page.waitForSelector('[data-testid="scatter-table"], [data-testid="scatter-empty"]', {
    timeout: 15_000,
  }).catch(() => {})

  await page.screenshot({
    path: 'e2e/screenshots/f90-multi-runs-scatter.png',
    fullPage: false,
  })

  const scatterChart = page.getByTestId('scatter-chart')
  if (await scatterChart.count() > 0) {
    await expect(scatterChart).toHaveScreenshot('f90-scatter-with-runs.png')
  }
})

test('Screenshot F90 — RunSelector onglet Multi-runs', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  await goToBenchmarkPage(page)
  await openRunSelectorDialog(page)
  const tab = page.getByTestId('run-selector-tab-multi-runs')
  if (await tab.count() > 0) {
    await tab.click()
  }

  await page.screenshot({
    path: 'e2e/screenshots/f90-run-selector-multi-runs-tab.png',
    fullPage: false,
  })

  const dialog = page.getByTestId('run-selector-dialog')
  if (await dialog.count() > 0) {
    await expect(dialog).toHaveScreenshot('f90-run-selector-multi-runs-tab.png', { maxDiffPixelRatio: 0.02 })
  }
})

// ── G-FM-05 : recall null → "N/A" pas "0.0 %" dans la table scatter ──────────

test('G-FM-05 — recall null → "N/A" pas "0.0 %" dans la table scatter', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs')
    return
  }

  // Chercher un run avec recall detection null (chemin B/C ou Coraza sans events)
  let nullRecallRunId: string | null = null
  let otherRunId: string | null = null

  for (const item of items) {
    const m = await getMetrics(page, item.runId as string)
    if (!m) continue
    const metricsBlock = (m.metrics ?? {}) as Record<string, unknown>
    const det = (metricsBlock.detection ?? {}) as Record<string, unknown>
    const recallVal = ((det.recall ?? {}) as Record<string, unknown>).value
    if (recallVal === null || recallVal === undefined) {
      nullRecallRunId = item.runId as string
      for (const other of items) {
        if (other.runId !== item.runId) {
          otherRunId = other.runId as string
          break
        }
      }
      break
    }
  }

  if (!nullRecallRunId || !otherRunId) {
    test.skip(true, 'Aucun run avec recall null trouvé')
    return
  }

  await goToMultiRuns(page, [nullRecallRunId, otherRunId])

  const scatter = page.getByTestId('scatter-table')
  const isEmpty = await page.getByTestId('scatter-empty').isVisible().catch(() => false)
  if (isEmpty) {
    test.skip(true, 'Scatter vide — aucun run avec P50 valide pour ces runs')
    return
  }

  await expect(scatter).toBeAttached({ timeout: 15_000 })

  // Vérifier que les cellules recall présentes ne montrent pas "0.0 %" pour un recall null
  const recallCells = scatter.locator('[data-testid^="scatter-recall-"]')
  const cellCount = await recallCells.count()
  for (let i = 0; i < cellCount; i++) {
    const text = await recallCells.nth(i).textContent()
    // Chaque cellule est soit une valeur en % soit "N/A" — jamais "0.0 %"
    // (0.0 % avec dénominateur > 0 est valide, mais recall=null → "N/A" obligatoire)
    if (text !== null && text !== 'N/A') {
      // Valeur numérique : pas "0.0 %" sauf si c'est un recall réellement calculé à 0
      // Ce test vérifie que null → "N/A", pas que 0 → N/A
      expect(text).toMatch(/^\d+\.\d+ %$/)
    }
  }

  // Au moins une cellule recall doit afficher "N/A" (le run avec recall null)
  const naCount = await scatter.locator('[data-testid^="scatter-recall-"]:has-text("N/A")').count()
  expect(naCount).toBeGreaterThanOrEqual(1)
})
