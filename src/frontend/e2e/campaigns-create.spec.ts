/**
 * Tests E2E — F92 : Bug création campagne adapterType null
 *
 * Critères couverts :
 * - C-CREATE-01 : Suivant sans toucher le sélecteur → étape 2 visible
 * - C-CREATE-02 : adapterType dans le payload POST /api/experiments est non-null
 * - C-CREATE-03 : sélection explicite Coraza → adapterType=coraza-crs dans le payload
 * - C-CREATE-04 : aucun adaptateur pour chemin A → adapter-empty-message visible
 *
 * Les tests skippent gracieusement si les prérequis ne sont pas satisfaits.
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function getAdapters(page: Page): Promise<{ items: Array<{ adapterType: string; name: string }> }> {
  const res = await page.request.get('/api/adapters')
  if (!res.ok()) return { items: [] }
  return res.json()
}

async function openCreateForm(page: Page, waitForSelect = false) {
  await page.goto('/campaigns')
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  await page.getByTestId('toggle-create-form').click()
  await expect(page.getByTestId('create-campaign-form')).toBeVisible({ timeout: 5_000 })
  if (waitForSelect) {
    // Attendre spécifiquement le <select> (adapters chargés et valides pour chemin A)
    await expect(page.locator('select[data-testid="adapter-select-0"]')).toBeVisible({ timeout: 10_000 })
  } else {
    // Attendre que les adaptateurs soient chargés (select visible ou AdapterRegister visible)
    await page.waitForSelector(
      '[data-testid="adapter-select-0"], [data-testid="adapter-empty-message"]',
      { timeout: 8_000 },
    )
  }
}

function hasValidAdapterForPathA(adapters: { items: Array<{ adapterType: string }> }): boolean {
  const pathASet = new Set(['modsecurity-crs', 'coraza-crs'])
  return adapters.items.some((a) => pathASet.has(a.adapterType))
}

// ── Tests ─────────────────────────────────────────────────────────────────────

test.describe('F92 — Création campagne : initialisation adapterType', () => {

  test('C-CREATE-01 — Suivant sans toucher le sélecteur passe à l\'étape 2', async ({ page }) => {
    const adapters = await getAdapters(page)
    if (!hasValidAdapterForPathA(adapters)) {
      test.skip(true, 'Prérequis absent : aucun adaptateur valide pour chemin A (modsecurity-crs ou coraza-crs)')
      return
    }

    await openCreateForm(page, true)

    // Attendre que le select ait une valeur valide (useEffect de synchronisation F92)
    const adapterSelect = page.locator('select[data-testid="adapter-select-0"]')
    await expect(adapterSelect).not.toHaveValue('', { timeout: 5_000 })

    // Remplir le nom
    await page.getByTestId('field-campaign-name').fill('C-CREATE-01 test F92')

    // Cliquer Suivant SANS toucher le sélecteur
    await page.getByTestId('next-campaign-step').click()

    // Vérifier qu'on est à l'étape 2 — aucun message "chemin A requiert"
    await expect(page.getByRole('heading', { level: 3 })).toContainText('Étape 2', { timeout: 5_000 })

    // Vérifier qu'aucune erreur "chemin A requiert ModSecurity ou Coraza" n'est affichée
    const error = page.getByTestId('create-error')
    if (await error.isVisible({ timeout: 500 }).catch(() => false)) {
      const errorText = await error.textContent()
      expect(errorText).not.toContain('chemin A requiert')
    }
  })

  test('C-CREATE-02 — adapterType dans le payload POST /api/experiments est non-null', async ({ page }) => {
    const adapters = await getAdapters(page)
    if (!hasValidAdapterForPathA(adapters)) {
      test.skip(true, 'Prérequis absent : aucun adaptateur valide pour chemin A')
      return
    }

    let capturedBody: unknown = null
    await page.route('**/api/experiments', async (route) => {
      if (route.request().method() === 'POST') {
        capturedBody = JSON.parse(route.request().postData() ?? '{}')
      }
      await route.continue()
    })

    await openCreateForm(page, true)

    const adapterSelect = page.locator('select[data-testid="adapter-select-0"]')
    // Attendre la synchronisation F92
    await expect(adapterSelect).not.toHaveValue('', { timeout: 5_000 })

    // Lire l'adapter affiché dans le select
    const selectedValue = await adapterSelect.inputValue()

    await page.getByTestId('field-campaign-name').fill('C-CREATE-02 test F92')

    // Passer à l'étape 2
    await page.getByTestId('next-campaign-step').click()
    await expect(page.getByRole('heading', { level: 3 })).toContainText('Étape 2', { timeout: 5_000 })

    // Soumettre à l'étape 2 (si scénarios disponibles)
    const submitBtn = page.getByTestId('submit-create-campaign')
    if (await submitBtn.isVisible({ timeout: 1_000 }).catch(() => false)) {
      await submitBtn.click()
      // Attendre que le POST soit intercepté
      await page.waitForTimeout(1_000)

      if (capturedBody !== null) {
        const body = capturedBody as { runs?: Array<{ adapterType: string }> }
        expect(body.runs).toBeDefined()
        expect(body.runs!.length).toBeGreaterThan(0)
        expect(body.runs![0].adapterType).not.toBeNull()
        expect(['modsecurity-crs', 'coraza-crs']).toContain(body.runs![0].adapterType)
        expect(body.runs![0].adapterType).toBe(selectedValue)
      }
    }
  })

  test('C-CREATE-03 — Sélection explicite Coraza → adapterType=coraza-crs dans le payload', async ({ page }) => {
    const adapters = await getAdapters(page)
    const hasCoraza = adapters.items.some((a) => a.adapterType === 'coraza-crs')
    if (!hasCoraza) {
      test.skip(true, 'Prérequis absent : coraza-crs non disponible dans les adaptateurs')
      return
    }

    let capturedBody: unknown = null
    await page.route('**/api/experiments', async (route) => {
      if (route.request().method() === 'POST') {
        capturedBody = JSON.parse(route.request().postData() ?? '{}')
      }
      await route.continue()
    })

    await openCreateForm(page, true)

    const adapterSelect = page.locator('select[data-testid="adapter-select-0"]')
    // Attendre que le select soit prêt (synchronisation F92)
    await expect(adapterSelect).not.toHaveValue('', { timeout: 5_000 })

    // Sélectionner coraza-crs
    await adapterSelect.selectOption('coraza-crs')
    expect(await adapterSelect.inputValue()).toBe('coraza-crs')

    await page.getByTestId('field-campaign-name').fill('C-CREATE-03 test F92')

    // Passer à l'étape 2
    await page.getByTestId('next-campaign-step').click()
    await expect(page.getByRole('heading', { level: 3 })).toContainText('Étape 2', { timeout: 5_000 })

    const submitBtn = page.getByTestId('submit-create-campaign')
    if (await submitBtn.isVisible({ timeout: 1_000 }).catch(() => false)) {
      await submitBtn.click()
      await page.waitForTimeout(1_000)

      if (capturedBody !== null) {
        const body = capturedBody as { runs?: Array<{ adapterType: string }> }
        expect(body.runs![0].adapterType).toBe('coraza-crs')
      }
    }
  })

  test('C-CREATE-04 — Aucun adaptateur pour chemin A → adapter-empty-message visible', async ({ page }) => {
    const adapters = await getAdapters(page)
    if (hasValidAdapterForPathA(adapters)) {
      test.skip(true, 'Prérequis non satisfait : des adaptateurs valides existent (cas rare en lab)')
      return
    }

    await openCreateForm(page)

    // Sans adapter valide → AdapterRegister affiché
    await expect(page.getByTestId('adapter-empty-message')).toBeVisible({ timeout: 3_000 })

    // Pas de <select> avec data-testid="adapter-select-0"
    const selectLocator = page.locator('select[data-testid="adapter-select-0"]')
    await expect(selectLocator).not.toBeVisible({ timeout: 1_000 })
  })

})
