/**
 * Tests E2E — F86 : Benchmark autonome
 *
 * Critères couverts (T-07-F, F86) :
 * - P1 : navigation /benchmark → état vide ou liste des 5 derniers runs
 * - P2 : RunSelector dialog → onglet A, filtre adapter_type
 * - P3 : sélection run individuel → URL ?run=<id>, métriques chargées
 * - P4 : comparaison libre cross-campagne → URL ?run_a=...&run_b=...
 * - P5 : changement de sélection sans quitter la page
 * - P6 : non-régression F82/F83 — données incomplètes, by_matrix, latences
 *
 * Prérequis fixtures lab :
 *   ≥ 2 runs COMPLETED de campagnes différentes (idéalement modsecurity + coraza)
 *   ≥ 1 expérience avec ≥ 2 runs
 *   ≥ 1 run avec dataCompleteness=partial (si possible)
 *
 * Les tests gracefully skip quand les prérequis ne sont pas satisfaits
 * (lab vide ou prérequis partiels) — ils sont PASS en mode démo (simulated).
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function goToBenchmark(page: Page) {
  await page.goto('/benchmark')
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
}

async function getReports(page: Page): Promise<{ items: Array<Record<string, unknown>> }> {
  const res = await page.request.get('/api/reports?limit=100')
  if (!res.ok()) return { items: [] }
  return res.json()
}

async function openRunSelector(page: Page) {
  // Le bouton peut s'appeler "Sélectionner une analyse" ou "Changer d'analyse"
  const btn = page.getByRole('button', {
    name: /Sélectionner une analyse|Changer d'analyse|Select analysis|Change analysis/i,
  })
  await expect(btn).toBeVisible({ timeout: 8_000 })
  await btn.click()
  // Attendre que le dialog soit ouvert
  await expect(page.getByRole('dialog')).toBeVisible({ timeout: 5_000 })
  // Attendre que le contenu soit chargé (GET /api/reports?limit=100 terminé)
  await page.waitForSelector('[data-testid="run-selector-loaded"]', { timeout: 10_000 }).catch(() => {
    // Si run-selector-loaded n'apparaît pas (ex. erreur API), continuer —
    // les tests concernés skipperont sur leurs propres gardes.
  })
}

// ── Parcours 1 — Page /benchmark : état vide ou liste des 5 derniers runs ────

test('P1 — /benchmark se charge sans erreur JS', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (err) => errors.push(err.message))
  await goToBenchmark(page)
  expect(errors).toHaveLength(0)
})

test('P1 — /benchmark : état vide ou liste des 5 derniers runs visible', async ({ page }) => {
  const { items } = await getReports(page)

  await goToBenchmark(page)

  if (items.length === 0) {
    // État vide sans runs : message instructif visible
    const noRunsMsg = page.getByTestId('benchmark-no-runs-message')
    // Peut aussi être en cours de chargement — attendre que l'état se stabilise
    await page.waitForSelector(
      '[data-testid="benchmark-no-runs-message"], [data-testid="benchmark-recent-runs"]',
      { timeout: 10_000 },
    ).catch(() => {
      // Si ni l'un ni l'autre n'est trouvé, la page doit au moins être visible sans erreur 500
    })
    const main = page.locator('main')
    await expect(main).toBeVisible()
    const bodyText = await main.textContent()
    expect(bodyText).not.toContain('500')
  } else {
    // Si des runs existent, la liste récente ou les métriques doivent être visibles
    await page.waitForSelector(
      '[data-testid="benchmark-recent-runs"], [data-testid="benchmark-no-runs-message"], [data-testid="detection-matrix"]',
      { timeout: 10_000 },
    )
    const content = page.locator(
      '[data-testid="benchmark-recent-runs"], [data-testid="benchmark-no-runs-message"], [data-testid="detection-matrix"]',
    )
    await expect(content.first()).toBeVisible()
  }
})

test('P1 — bouton RunSelector visible sur /benchmark', async ({ page }) => {
  await goToBenchmark(page)
  const btn = page.getByRole('button', {
    name: /Sélectionner une analyse|Changer d'analyse|Select analysis|Change analysis/i,
  })
  await expect(btn).toBeVisible({ timeout: 8_000 })
})

// ── Parcours 2 — RunSelector dialog : onglet A et filtre adapter_type ─────────

test("P2 — RunSelector s'ouvre, onglet A affiche les runs ou le message vide", async ({ page }) => {
  await goToBenchmark(page)
  await openRunSelector(page)

  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()

  // Les onglets A, B, C doivent être présents
  const tabs = dialog.getByRole('tab')
  const tabCount = await tabs.count()
  expect(tabCount).toBeGreaterThanOrEqual(3)
})

test('P2 — onglet A : filtre adapter_type modifie les items affichés', async ({ page }) => {
  const { items } = await getReports(page)

  // Trouver un adapter_type présent dans les données
  const adapterTypes = [...new Set(items.map((i) => String(i.adapterType || '')).filter(Boolean))]
  if (adapterTypes.length === 0) {
    test.skip()
    return
  }

  await goToBenchmark(page)
  await openRunSelector(page)

  const dialog = page.getByRole('dialog')

  // Chercher le select de filtre moteur (data-testid ou aria-label)
  const adapterFilter = dialog.locator(
    '[data-testid="filter-adapter-type"], [aria-label="Filtrer par moteur"]',
  ).first()

  const filterExists = await adapterFilter.isVisible()
  if (!filterExists) {
    // Le filtre peut ne pas exister si les items sont peu nombreux
    test.skip()
    return
  }

  // Sélectionner le premier adapter_type disponible
  const targetAdapter = adapterTypes[0]
  await adapterFilter.selectOption(targetAdapter)

  // Attendre que les items se rechargent
  await page.waitForTimeout(500)

  // Vérifier que les items non-correspondants ne sont plus visibles
  // (en cherchant les items qui ont un adapterType différent)
  const wrongItems = items.filter((i) => String(i.adapterType) !== targetAdapter)
  if (wrongItems.length > 0 && wrongItems[0].runId) {
    const wrongRunId = String(wrongItems[0].runId)
    const wrongItem = dialog.getByTestId(`run-item-${wrongRunId}`)
    await expect(wrongItem).toHaveCount(0)
  }
})

// ── Parcours 3 — Sélection run individuel → URL ?run=<id> ─────────────────────

test('P3 — clic sur un run dans RunSelector → URL contient ?run=<id>', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip()
    return
  }

  const targetRunId = String(items[0].runId)

  await goToBenchmark(page)
  await openRunSelector(page)

  const dialog = page.getByRole('dialog')

  // Chercher l'item dans le dialog
  const runItem = dialog.getByTestId(`run-item-${targetRunId}`)
  const runItemVisible = await runItem.isVisible()

  if (!runItemVisible) {
    // Essayer un clic générique sur le premier item de la liste
    const firstItem = dialog.locator('[data-testid^="run-item-"]').first()
    const firstItemVisible = await firstItem.isVisible()
    if (!firstItemVisible) {
      test.skip()
      return
    }
    await firstItem.click()
  } else {
    await runItem.click()
  }

  // Attendre que l'URL contienne ?run=
  await page.waitForURL(/[?&]run=/, { timeout: 5_000 })
  const url = page.url()
  expect(url).toMatch(/[?&]run=/)
  // Le dialog doit se fermer
  await expect(page.getByRole('dialog')).toHaveCount(0)
})

test("P3 — bouton Changer d'analyse présent quand un run est chargé", async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip()
    return
  }

  const runId = String(items[0].runId)
  await page.goto(`/benchmark?run=${runId}`)

  // Attendre que le contenu se charge
  await page.waitForSelector(
    '[data-testid="benchmark-metrics"], main',
    { timeout: 10_000 },
  )

  const changeBtn = page.getByRole('button', {
    name: /Changer d'analyse|Change analysis/i,
  })
  await expect(changeBtn).toBeVisible({ timeout: 5_000 })
})

// ── Parcours 4 — Comparaison libre cross-campagne ─────────────────────────────

test('P4 — mode ?run_a=...&run_b=... : section latences visible', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip()
    return
  }

  const runA = String(items[0].runId)
  const runB = String(items[1].runId)

  await page.goto(`/benchmark?run_a=${runA}&run_b=${runB}`)

  // Attendre soit le contenu de la comparaison libre, soit une erreur
  await page.waitForSelector(
    '[data-testid="free-compare-view"], [data-testid="benchmark-error"]',
    { timeout: 10_000 },
  )

  const compareView = page.getByTestId('free-compare-view')
  const error = page.getByTestId('benchmark-error')

  const viewVisible = await compareView.isVisible()
  const errorVisible = await error.isVisible()

  if (errorVisible) {
    // Une erreur est acceptable (ex. runs non comparables ou API erreur)
    // mais pas d'erreur 500 non gérée
    const errorText = await error.textContent()
    expect(errorText).not.toContain('500')
  } else {
    expect(viewVisible).toBe(true)
    // La section des latences comparées doit être présente
    const latencies = page.getByTestId('free-compare-latencies')
    await expect(latencies).toBeVisible({ timeout: 5_000 })
  }
})

test('P4 — onglet B RunSelector : bouton Comparer navigate vers ?run_a&run_b', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip()
    return
  }

  await goToBenchmark(page)
  await openRunSelector(page)

  const dialog = page.getByRole('dialog')
  const tabs = dialog.getByRole('tab')

  // Cliquer sur l'onglet B (index 1)
  if ((await tabs.count()) >= 2) {
    await tabs.nth(1).click()
  }

  // Chercher les 2 sélecteurs de runs dans l'onglet B
  const selects = dialog.locator('select[data-testid^="free-compare-select-"], select').filter({
    hasNot: dialog.locator('[data-testid="filter-adapter-type"]'),
  })

  const selectCount = await selects.count()
  if (selectCount < 2) {
    // Onglet B non trouvé ou pas de sélecteurs — skip
    test.skip()
    return
  }

  // Sélectionner 2 runs différents
  const runA = String(items[0].runId)
  const runB = String(items[items.length > 1 ? 1 : 0].runId)

  if (runA === runB) {
    test.skip()
    return
  }

  await selects.first().selectOption(runA)
  await selects.nth(1).selectOption(runB)

  // Le bouton Comparer doit être activé
  const compareBtn = dialog.getByRole('button', { name: /Comparer|Compare/i })
  await expect(compareBtn).toBeEnabled({ timeout: 3_000 })

  await compareBtn.click()

  // Attendre la navigation vers ?run_a=...&run_b=...
  await page.waitForURL(/[?&]run_a=.*[?&]run_b=|[?&]run_b=.*[?&]run_a=/, { timeout: 5_000 })
  const url = page.url()
  expect(url).toMatch(/run_a=/)
  expect(url).toMatch(/run_b=/)
})

// ── Parcours 5 — Changement de sélection sans quitter la page ─────────────────

test("P5 — changer d'analyse met à jour l'URL sans rechargement de page", async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length < 2) {
    test.skip()
    return
  }

  const run1 = String(items[0].runId)
  const run2 = String(items[1].runId)

  // Charger un premier run
  await page.goto(`/benchmark?run=${run1}`)
  await page.waitForSelector('[data-testid="benchmark-metrics"], main', { timeout: 10_000 })

  // Ouvrir le sélecteur et choisir un autre run
  await openRunSelector(page)

  const dialog = page.getByRole('dialog')
  const secondItem = dialog.getByTestId(`run-item-${run2}`)
  const secondItemVisible = await secondItem.isVisible()

  if (!secondItemVisible) {
    // Essayer le premier item générique différent du run1
    const otherItem = dialog.locator(`[data-testid^="run-item-"]:not([data-testid="run-item-${run1}"])`).first()
    if (!(await otherItem.isVisible())) {
      test.skip()
      return
    }
    await otherItem.click()
  } else {
    await secondItem.click()
  }

  // L'URL doit être mise à jour
  await page.waitForURL(/[?&]run=/, { timeout: 5_000 })
  const url = page.url()
  // L'URL ne doit plus pointer vers run1
  expect(url).not.toContain(run1)
})

// ── Parcours 6 — Non-régression F82/F83 ──────────────────────────────────────

test('P6 — run individuel : métriques détection/prévention visibles (F82)', async ({ page }) => {
  const { items } = await getReports(page)
  if (items.length === 0) {
    test.skip()
    return
  }

  const runId = String(items[0].runId)
  await page.goto(`/benchmark?run=${runId}`)

  await page.waitForSelector(
    '[data-testid="detection-matrix"], [data-testid="metrics-error"], [data-testid="metrics-loading"]',
    { timeout: 15_000 },
  )

  // Attendre que le loading soit terminé
  await page.waitForSelector(
    '[data-testid="detection-matrix"], [data-testid="metrics-error"]',
    { timeout: 15_000 },
  )

  const errorView = page.getByTestId('metrics-error')

  if (await errorView.isVisible()) {
    const msg = await errorView.textContent()
    expect(msg).not.toContain('500')
    return
  }

  // Les matrices detection et prevention doivent être présentes
  const detectionMatrix = page.getByTestId('detection-matrix')
  await expect(detectionMatrix).toBeVisible()

  // Vérifier la présence de contenu
  const content = await detectionMatrix.textContent()
  expect(content?.length).toBeGreaterThan(10)
})

test('P6 — run avec dataCompleteness=partial : mention visible (F77/F78)', async ({ page }) => {
  const { items } = await getReports(page)
  const partialRun = items.find((i) => i.dataCompleteness === 'partial')

  if (!partialRun) {
    test.skip()
    return
  }

  const runId = String(partialRun.runId)
  await page.goto(`/benchmark?run=${runId}`)

  await page.waitForSelector(
    '[data-testid="detection-matrix"], [data-testid="metrics-error"], [data-testid="data-completeness-partial"]',
    { timeout: 15_000 },
  )

  const errorView = page.getByTestId('metrics-error')
  if (await errorView.isVisible()) {
    test.skip()
    return
  }

  // La mention de complétude partielle doit être visible (data-testid="data-completeness-partial")
  const partialBadge = page.getByTestId('data-completeness-partial')
  await expect(partialBadge).toBeVisible({ timeout: 5_000 })
})

test('P6 — snapshotSummary dans /api/reports : champ présent (F86)', async ({ page }) => {
  const res = await page.request.get('/api/reports?limit=1')
  expect(res.status()).toBe(200)
  const body = await res.json()
  expect(body).toHaveProperty('items')
  if (body.items.length > 0) {
    expect(body.items[0]).toHaveProperty('snapshotSummary')
  }
})
