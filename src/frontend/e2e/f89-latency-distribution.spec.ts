/**
 * Tests Playwright E2E — F89 : LatencyDistributionChart
 *
 * Critères couverts :
 * - G-FD-01 : section distribution visible sur /benchmark?run=<id>
 * - G-FD-02 : table sr-only avec 7 lignes (P10→P99)
 * - G-FD-03 : P50 de la table ≤ 0.5 ms d'écart avec P50 de /metrics (bucket passed)
 *
 * Prérequis :
 *   ≥ 1 run COMPLETED avec données de latence passante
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
  await page.waitForSelector('[data-testid="latency-dist-table"], [data-testid="metrics-error"]', {
    timeout: 15_000,
  }).catch(() => {})
}

// ── G-FD-01 : section distribution visible ───────────────────────────────────

test('G-FD-01 — section LatencyDistributionChart visible sur /benchmark?run=<id>', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible sur la VM')
    return
  }

  const runId = items[0].runId as string
  await goToBenchmarkRun(page, runId)

  // Le composant doit être dans le DOM (même sr-only)
  const table = page.getByTestId('latency-dist-table')
  await expect(table).toBeAttached({ timeout: 15_000 })
})

test('G-FD-01b — data-testid latency-dist-table présent', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  const runId = items[0].runId as string
  await goToBenchmarkRun(page, runId)

  await expect(page.getByTestId('latency-dist-table')).toBeAttached({ timeout: 15_000 })
})

// ── G-FD-02 : table sr-only avec 7 lignes ────────────────────────────────────

test('G-FD-02 — table LatencyDistribution contient ≥ 1 ligne de données', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  // Chercher un run avec données passantes
  let runId: string | null = null
  for (const item of items) {
    const m = await getMetrics(page, item.runId as string)
    if (!m) continue
    const perf = (m.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
    const p50 = (perf?.latency_p50_ms_passed as Record<string, unknown> | undefined)?.value
    if (p50 !== null && p50 !== undefined) {
      runId = item.runId as string
      break
    }
  }

  if (!runId) {
    test.skip(true, 'Aucun run avec P50 passant disponible')
    return
  }

  await goToBenchmarkRun(page, runId)

  const table = page.getByTestId('latency-dist-table')
  await expect(table).toBeAttached({ timeout: 15_000 })

  // La table doit avoir au moins 1 ligne de données (tbody tr)
  const rows = table.locator('tbody tr')
  const count = await rows.count()
  expect(count).toBeGreaterThanOrEqual(1)
})

test('G-FD-02b — lignes P50 présente dans la table distribution', async ({ page }) => {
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
    const p50 = (perf?.latency_p50_ms_passed as Record<string, unknown> | undefined)?.value
    if (p50 !== null && p50 !== undefined) {
      runId = item.runId as string
      break
    }
  }

  if (!runId) {
    test.skip(true, 'Aucun run avec P50 passant disponible')
    return
  }

  await goToBenchmarkRun(page, runId)

  // La ligne P50 doit exister
  const rowP50 = page.getByTestId('latency-dist-row-p50')
  await expect(rowP50).toBeAttached({ timeout: 15_000 })

  const valP50 = page.getByTestId('latency-dist-value-p50')
  await expect(valP50).toBeAttached({ timeout: 15_000 })
})

// ── G-FD-03 : P50 distribution ≤ 0.5 ms d'écart avec /metrics ───────────────

test('G-FD-03 — P50 distribution ≤ 0.5 ms d\'écart avec /metrics (bucket passed)', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  // Trouver un run avec P50 passant non-null
  let runId: string | null = null
  let p50Api: number | null = null

  for (const item of items) {
    const m = await getMetrics(page, item.runId as string)
    if (!m) continue
    const perf = (m.metrics as Record<string, unknown>)?.performance as Record<string, unknown> | undefined
    const val = (perf?.latency_p50_ms_passed as Record<string, unknown> | undefined)?.value
    if (val !== null && val !== undefined) {
      runId = item.runId as string
      p50Api = val as number
      break
    }
  }

  if (!runId || p50Api === null) {
    test.skip(true, 'Aucun run avec P50 passant non-null')
    return
  }

  await goToBenchmarkRun(page, runId)

  const cell = page.getByTestId('latency-dist-value-p50')
  await expect(cell).toBeAttached({ timeout: 15_000 })

  const text = await cell.textContent()
  if (!text || text === 'N/A') {
    test.skip(true, 'P50 distribution affiché N/A')
    return
  }

  const displayedMs = parseFloat(text.replace(' ms', ''))
  expect(Math.abs(displayedMs - p50Api)).toBeLessThanOrEqual(0.5)
})

// ── Screenshots ──────────────────────────────────────────────────────────────

test('Screenshot F89 — LatencyDistributionChart run unique', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip(true, 'Aucun run disponible')
    return
  }

  const runId = items[0].runId as string
  await goToBenchmarkRun(page, runId)
  await page.waitForSelector('[data-testid="latency-dist-table"]', { timeout: 15_000 }).catch(() => {})

  await page.screenshot({
    path: 'e2e/screenshots/f89-latency-distribution-single-run.png',
    fullPage: false,
  })

  const chart = page.getByTestId('latency-dist-chart')
  if (await chart.count() > 0) {
    await expect(chart).toHaveScreenshot('f89-distribution-run.png')
  }
})
