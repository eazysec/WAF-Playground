/**
 * Tests E2E — default_path par target dans le Playground
 *
 * Vérifie que le champ Path du Composeur se pré-remplit avec le bon
 * default_path quand on sélectionne une target, y compris au rechargement.
 */
import { test, expect } from '@playwright/test'

const TARGETS = [
  { id: 'default',    expectedPath: '/lab/http' },
  { id: 'juice-shop', expectedPath: '/rest/products/search?q=' },
  { id: 'dvwa',       expectedPath: '/login.php' },
]

const TARGET_SELECT = '[data-testid="playground-target"]'
const PATH_INPUT    = 'input[placeholder="/lab/sql?id=1"]'

async function goToPlayground(page: import('@playwright/test').Page) {
  await page.goto('/investigation')
  // Vide sessionStorage après la navigation (ne pas utiliser addInitScript qui s'exécute à chaque reload)
  await page.evaluate(() => sessionStorage.clear())
  await page.getByTestId('tab-playground').click()
  await expect(page.locator(TARGET_SELECT).locator('option')).toHaveCount(3, { timeout: 10_000 })
}

test('API /api/playground/targets retourne default_path correct', async ({ request }) => {
  const resp = await request.get('/api/playground/targets')
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()

  for (const { id, expectedPath } of TARGETS) {
    const target = data.targets.find((t: { id: string }) => t.id === id)
    expect(target, `target ${id} absent de l'API`).toBeTruthy()
    expect(target.default_path, `default_path incorrect pour ${id}`).toBe(expectedPath)
  }
})

for (const { id, expectedPath } of TARGETS) {
  test(`Sélection target "${id}" → Path = "${expectedPath}"`, async ({ page }) => {
    await goToPlayground(page)
    await page.locator(TARGET_SELECT).selectOption(id)
    await expect(page.locator(PATH_INPUT)).toHaveValue(expectedPath, { timeout: 3_000 })
  })
}

test('Rechargement avec DVWA sélectionné → Path = "/login.php"', async ({ page }) => {
  // 1. Page vierge, sélectionner DVWA
  await goToPlayground(page)
  await page.locator(TARGET_SELECT).selectOption('dvwa')
  await expect(page.locator(PATH_INPUT)).toHaveValue('/login.php', { timeout: 3_000 })

  // 2. Reload — sessionStorage conserve la sélection (on ne le vide pas ici)
  await page.reload()
  await page.getByTestId('tab-playground').click()
  await expect(page.locator(TARGET_SELECT).locator('option')).toHaveCount(3, { timeout: 10_000 })

  // 3. DVWA toujours sélectionné, Path = /login.php
  await expect(page.locator(TARGET_SELECT)).toHaveValue('dvwa')
  await expect(page.locator(PATH_INPUT)).toHaveValue('/login.php', { timeout: 5_000 })
})
