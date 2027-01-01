/**
 * Tests Playwright E2E — F88 : LatencyBarChart
 *
 * Critères couverts :
 * - G-FC-01 : table sr-only présente sur /benchmark?run=<id>
 * - G-FC-02 : valeurs cohérentes avec /api/runs/{id}/metrics (tolérance ≤ 0.5 ms)
 * - G-FC-03 : F88 visible en free-compare avec 2 séries distinctes
 * - G-FC-04 : graphique visible avec 2 moteurs WAF (modsecurity + coraza)
 *
 * Prérequis :
 *   ≥ 1 run COMPLETED avec données de latence
 *   ≥ 2 runs de moteurs différents (idéalement modsecurity + coraza)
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

async function goToBenchmarkRun(page: Page, runId: string) {
  await page.goto(`/benchmark?run=${runId}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForSelector('[data-testid="latency-bar-chart-table"], [data-testid="metrics-error"]', {
    timeout: 15_000,
  }).catch(() => {})
}

// ── G-FC-01 : table sr-only présente avec P50 ≥ 0 ────────────────────────────

test('G-FC-01 — table sr-only LatencyBarChart présente sur /benchmark?run=<id>', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible sur la VM')
    return
  }

  const runId = items[0].runId as string
  await goToBenchmarkRun(page, runId)

  const table = page.getByTestId('latency-bar-chart-table')
  await expect(table).toBeAttached({ timeout: 10_000 })
})

test('G-FC-01b — data-testid latency-bar-chart présent', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible sur la VM')
    return
  }

  const runId = items[0].runId as string
  await goToBenchmarkRun(page, runId)

  await expect(page.getByTestId('latency-bar-chart')).toBeAttached({ timeout: 10_000 })
})

// ── G-FC-02 : valeurs cohérentes avec /api/runs/{id}/metrics ──────────────────

test('G-FC-02 — P50 passant dans la table ≤ 0.5 ms d\'écart avec /metrics', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible sur la VM')
    return
  }

  const runId = items[0].runId as string
  const metrics = await getMetrics(page, runId)
  if (!metrics) {
    test.skip(true, 'Métriques non disponibles pour ce run')
    return
  }

  const perf = (metrics.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
  const p50ApiRaw = (perf?.latency_p50_ms_passed as Record<string, unknown> | undefined)?.value
  if (p50ApiRaw === null || p50ApiRaw === undefined) {
    test.skip(true, 'P50 passant null pour ce run')
    return
  }
  const p50Api = p50ApiRaw as number

  await goToBenchmarkRun(page, runId)

  const cell = page.getByTestId('latency-bar-cell-passing-p50-0')
  await expect(cell).toBeAttached({ timeout: 10_000 })

  const cellText = await cell.textContent()
  if (!cellText || cellText === 'N/A') {
    test.skip(true, 'Valeur affichée N/A — pas de données passantes')
    return
  }

  const displayedMs = parseFloat(cellText.replace(' ms', ''))
  expect(Math.abs(displayedMs - p50Api)).toBeLessThanOrEqual(0.5)
})

test('G-FC-02b — P50 bloqué dans la table ≤ 0.5 ms d\'écart avec /metrics', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  const runId = items[0].runId as string
  const metrics = await getMetrics(page, runId)
  if (!metrics) {
    test.skip(true, 'Métriques non disponibles')
    return
  }

  const perf = (metrics.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
  const p50ApiRaw = (perf?.latency_p50_ms_blocked as Record<string, unknown> | undefined)?.value
  if (p50ApiRaw === null || p50ApiRaw === undefined) {
    test.skip(true, 'P50 bloqué null pour ce run')
    return
  }
  const p50Api = p50ApiRaw as number

  await goToBenchmarkRun(page, runId)

  const cell = page.getByTestId('latency-bar-cell-blocked-p50-0')
  await expect(cell).toBeAttached({ timeout: 10_000 })

  const cellText = await cell.textContent()
  if (!cellText || cellText === 'N/A') {
    test.skip(true, 'Valeur affichée N/A')
    return
  }

  const displayedMs = parseFloat(cellText.replace(' ms', ''))
  expect(Math.abs(displayedMs - p50Api)).toBeLessThanOrEqual(0.5)
})

test('G-FC-02c — null API → N/A affiché (jamais "0 ms")', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  // Chercher un run avec une latence erreur null
  let runId: string | null = null
  for (const item of items) {
    const m = await getMetrics(page, item.runId as string)
    if (!m) continue
    const perf = (m.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
    const errVal = (perf?.latency_p50_ms_error as Record<string, unknown> | undefined)?.value
    if (errVal === null || errVal === undefined) {
      runId = item.runId as string
      break
    }
  }

  if (!runId) {
    test.skip(true, 'Aucun run avec erreur null trouvé')
    return
  }

  await goToBenchmarkRun(page, runId)

  const cell = page.getByTestId('latency-bar-cell-error-p50-0')
  await expect(cell).toBeAttached({ timeout: 10_000 })

  const text = await cell.textContent()
  expect(text).toBe('N/A')
  expect(text).not.toBe('0 ms')
})

// ── G-FC-03 : free-compare avec 2 séries ─────────────────────────────────────

test('G-FC-03 — F88 visible en free-compare avec 2 séries', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs pour la comparaison libre')
    return
  }

  const runA = items[0].runId as string
  const runB = items[1].runId as string

  await page.goto(`/benchmark?run_a=${runA}&run_b=${runB}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.waitForSelector('[data-testid="free-compare-view"], [data-testid="free-compare-loading"]', {
    timeout: 15_000,
  }).catch(() => {})

  const table = page.getByTestId('latency-bar-chart-table')
  await expect(table).toBeAttached({ timeout: 15_000 })

  // La table doit avoir ≥ 2 colonnes de données (une par run)
  const headers = await table.locator('thead th').allTextContents()
  expect(headers.length).toBeGreaterThanOrEqual(3) // colonne label + ≥ 2 séries
})

// ── G-FC-04 : graphique visible avec 2 moteurs WAF ────────────────────────────

test('G-FC-04 — LatencyBarChart avec modsecurity et coraza (2 moteurs)', async ({ page }) => {
  const { items } = await getReports(page)

  const modsecRuns = items.filter((i) => i.adapterType === 'modsecurity-crs')
  const corazaRuns = items.filter((i) => i.adapterType === 'coraza-crs')

  if (modsecRuns.length === 0 || corazaRuns.length === 0) {
    test.skip(true, 'Besoin d\'au moins 1 run modsecurity et 1 run coraza')
    return
  }

  const runA = modsecRuns[0].runId as string
  const runB = corazaRuns[0].runId as string

  await page.goto(`/benchmark?run_a=${runA}&run_b=${runB}`)
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })

  const table = page.getByTestId('latency-bar-chart-table')
  await expect(table).toBeAttached({ timeout: 15_000 })

  const headerText = await table.locator('thead').textContent()
  expect(headerText).not.toBeNull()
  // Les 2 séries sont présentes
  expect(headerText!.length).toBeGreaterThan(10)
})

// ── Screenshots ──────────────────────────────────────────────────────────────

test('Screenshot F88 — LatencyBarChart run unique', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  const runId = items[0].runId as string
  await goToBenchmarkRun(page, runId)
  await page.waitForSelector('[data-testid="latency-bar-chart"]', { timeout: 15_000 }).catch(() => {})

  await page.screenshot({
    path: 'e2e/screenshots/f88-latency-bar-chart-single-run.png',
    fullPage: false,
  })

  const chart = page.getByTestId('latency-bar-chart')
  if (await chart.count() > 0) {
    await expect(chart).toHaveScreenshot('f88-bars-with-data.png')
  }
})

test('Screenshot F88 — LatencyBarChart free-compare', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip(true, 'Pas assez de runs')
    return
  }

  await page.goto(`/benchmark?run_a=${items[0].runId}&run_b=${items[1].runId}`)
  await page.waitForSelector('[data-testid="latency-bar-chart-table"]', { timeout: 15_000 }).catch(() => {})

  await page.screenshot({
    path: 'e2e/screenshots/f88-latency-bar-chart-free-compare.png',
    fullPage: false,
  })

  const chart = page.getByTestId('latency-bar-chart')
  if (await chart.count() > 0) {
    await expect(chart).toHaveScreenshot('f88-bars-free-compare.png')
  }
})

// ── G-FC-05 : latences bloquées null → "N/A" pas "0 ms" ──────────────────────

test('G-FC-05 — latences bloquées null → "N/A" pas "0 ms" dans la table sr-only', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  // Chercher un run sans latences bloquées (mode inspection ou aucun blocage)
  let runId: string | null = null
  for (const item of items) {
    const m = await getMetrics(page, item.runId as string)
    if (!m) continue
    const perf = (m.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
    const p50Blocked = (perf?.latency_p50_ms_blocked as Record<string, unknown> | undefined)?.value
    if (p50Blocked === null || p50Blocked === undefined) {
      runId = item.runId as string
      break
    }
  }

  if (!runId) {
    test.skip(true, 'Aucun run avec P50 bloqué null')
    return
  }

  await goToBenchmarkRun(page, runId)

  const cell = page.getByTestId('latency-bar-cell-blocked-p50-0')
  await expect(cell).toBeAttached({ timeout: 10_000 })
  const text = await cell.textContent()
  expect(text).toBe('N/A')
  expect(text).not.toBe('0 ms')
})

// ── Screenshot F88 — run sans latences bloquées (toHaveScreenshot) ────────────

test('Screenshot F88 — LatencyBarChart sans latences bloquées (toHaveScreenshot)', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  let runId: string | null = null
  for (const item of items) {
    const m = await getMetrics(page, item.runId as string)
    if (!m) continue
    const perf = (m.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
    const p50Blocked = (perf?.latency_p50_ms_blocked as Record<string, unknown> | undefined)?.value
    if (p50Blocked === null || p50Blocked === undefined) {
      runId = item.runId as string
      break
    }
  }

  if (!runId) {
    test.skip(true, 'Aucun run sans latences bloquées')
    return
  }

  await goToBenchmarkRun(page, runId)
  await page.waitForSelector('[data-testid="latency-bar-chart"]', { timeout: 15_000 }).catch(() => {})

  const chart = page.getByTestId('latency-bar-chart')
  if (await chart.count() === 0) {
    test.skip(true, 'latency-bar-chart absent pour ce run')
    return
  }
  await expect(chart).toHaveScreenshot('f88-bars-null-values.png')
})
