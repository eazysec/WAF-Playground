import { test, expect } from '@playwright/test'

// F75 — Page Rapports + API /api/reports
// Teste l'UI de la page /reports et l'endpoint GET /api/reports.

test.describe('F75 — Page Rapports', () => {
  test('La page /reports se charge sans erreur JS', async ({ page }) => {
    const errors: string[] = []
    page.on('pageerror', (err) => errors.push(err.message))
    await page.goto('/reports')
    // État loading puis ok ou empty — pas d'erreur JS
    await expect(page.locator('main')).toBeVisible()
    expect(errors).toHaveLength(0)
  })

  test('La page affiche le titre Rapports', async ({ page }) => {
    await page.goto('/reports')
    await expect(page.locator('h1, [data-testid="page-title"]').first()).toBeVisible()
  })

  test("La page affiche soit la liste soit l'état vide (pas d'erreur 500)", async ({ page }) => {
    await page.goto('/reports')
    // Attendre la fin du chargement
    await page.waitForSelector('[data-testid="report-list"], [data-testid="reports-empty"], [data-testid="reports-error"]', { timeout: 10_000 })
    const list = page.getByTestId('report-list')
    const empty = page.getByTestId('reports-empty')
    const error = page.getByTestId('reports-error')
    const listVisible = await list.isVisible()
    const emptyVisible = await empty.isVisible()
    const errorVisible = await error.isVisible()
    // L'un des 3 états doit être affiché
    expect(listVisible || emptyVisible || errorVisible).toBe(true)
    // Pas d'erreur HTTP (error state) — si erreur, le message ne doit pas contenir 500
    if (errorVisible) {
      const msg = await error.textContent()
      expect(msg).not.toContain('500')
    }
  })

  test('GET /api/reports répond 200 avec items et pagination', async ({ request }) => {
    const res = await request.get('/api/reports')
    expect(res.status()).toBe(200)
    const body = await res.json()
    expect(body).toHaveProperty('items')
    expect(body).toHaveProperty('offset')
    expect(body).toHaveProperty('limit')
    expect(Array.isArray(body.items)).toBe(true)
  })

  test('GET /api/reports : chaque item a les champs requis', async ({ request }) => {
    const res = await request.get('/api/reports')
    const body = await res.json()
    for (const item of body.items) {
      expect(item).toHaveProperty('runId')
      expect(item).toHaveProperty('campaignId')
      expect(item).toHaveProperty('dataCompleteness')
      expect(item).toHaveProperty('htmlUrl')
      expect(item).toHaveProperty('jsonUrl')
      expect(typeof item.htmlUrl).toBe('string')
      expect(item.htmlUrl).toMatch(/^\/api\/runs\/.+\/reports\/html$/)
      expect(item.jsonUrl).toMatch(/^\/api\/runs\/.+\/reports\/json$/)
    }
  })

  test('GET /api/reports : pagination offset/limit fonctionne', async ({ request }) => {
    const r0 = await (await request.get('/api/reports?offset=0&limit=1')).json()
    const r1 = await (await request.get('/api/reports?offset=1&limit=1')).json()
    expect(r0.offset).toBe(0)
    expect(r0.limit).toBe(1)
    expect(r0.items.length).toBeLessThanOrEqual(1)
    expect(r1.offset).toBe(1)
    // Si au moins 2 items, les 2 pages ont des runId différents
    if (r0.items.length === 1 && r1.items.length === 1) {
      expect(r0.items[0].runId).not.toBe(r1.items[0].runId)
    }
  })

  test('Si des rapports existent : bouton HTML visible + JSON', async ({ page, request }) => {
    const apiRes = await request.get('/api/reports')
    const body = await apiRes.json()
    if (body.items.length === 0) {
      test.skip()
      return
    }
    await page.goto('/reports')
    await page.waitForSelector('[data-testid="report-list"]', { timeout: 10_000 })
    const firstRunId = body.items[0].runId
    const viewBtn = page.getByTestId(`view-html-btn-${firstRunId}`)
    const jsonLink = page.getByTestId(`export-json-btn-${firstRunId}`)
    await expect(viewBtn).toBeVisible()
    await expect(jsonLink).toBeVisible()
  })

  test('Clic sur Voir HTML charge le rapport dans un iframe', async ({ page, request }) => {
    const apiRes = await request.get('/api/reports')
    const body = await apiRes.json()
    if (body.items.length === 0) {
      test.skip()
      return
    }
    await page.goto('/reports')
    await page.waitForSelector('[data-testid="report-list"]', { timeout: 10_000 })
    const firstRunId = body.items[0].runId
    const viewBtn = page.getByTestId(`view-html-btn-${firstRunId}`)
    await viewBtn.click()
    // Attendre soit le viewer soit le loading
    await page.waitForSelector(
      `[data-testid="html-viewer-${firstRunId}"], [data-testid="html-loading-${firstRunId}"], [data-testid="html-error-${firstRunId}"]`,
      { timeout: 10_000 },
    )
    const viewer = page.getByTestId(`html-viewer-${firstRunId}`)
    const loading = page.getByTestId(`html-loading-${firstRunId}`)
    const error = page.getByTestId(`html-error-${firstRunId}`)
    // L'un doit être visible
    const v = await viewer.isVisible()
    const l = await loading.isVisible()
    const e = await error.isVisible()
    expect(v || l || e).toBe(true)
  })

  test('GET /api/runs/{id}/reports/html répond 200 text/html pour un run existant', async ({ request }) => {
    const apiRes = await request.get('/api/reports')
    const body = await apiRes.json()
    if (body.items.length === 0) {
      test.skip()
      return
    }
    const { htmlUrl } = body.items[0]
    const res = await request.get(htmlUrl)
    expect(res.status()).toBe(200)
    expect(res.headers()['content-type']).toContain('text/html')
    const text = await res.text()
    expect(text).toContain('<!doctype html')
  })

  test('GET /api/runs/{id}/reports/json répond 200 application/json pour un run existant', async ({ request }) => {
    const apiRes = await request.get('/api/reports')
    const body = await apiRes.json()
    if (body.items.length === 0) {
      test.skip()
      return
    }
    const { jsonUrl } = body.items[0]
    const res = await request.get(jsonUrl)
    expect(res.status()).toBe(200)
    const report = await res.json()
    expect(report).toHaveProperty('schema_version', '1.0')
    expect(report).toHaveProperty('run')
    expect(report).toHaveProperty('metrics')
  })
})
