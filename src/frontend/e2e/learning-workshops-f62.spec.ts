/**
 * Tests E2E — F62 : Journey Declarative
 *
 * Critères couverts :
 * - 8 ateliers : CTA contextuel selon nature/destination
 * - Protections : métadonnées invalides → atelier consultable, pas de navigation invalide
 * - Instructions en nouvel onglet : lien ↗ présent dans le dialog
 * - Investigation : ?tab=playground → onglet Playground actif
 * - WorkshopInstructions : route /learning/{id}/instructions accessible
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function goToLearning(page: Page) {
  await page.goto('/learning')
  await page.evaluate(() => localStorage.removeItem('waf-learning-tab'))
  await page.reload()
  await expect(page.getByTestId('workshop-list')).toBeVisible({ timeout: 15_000 })
}

async function openWorkshopDialog(page: Page, workshopId: string) {
  await page.getByTestId(`consult-btn-${workshopId}`).click()
  // Attendre que le contenu soit chargé (spinner absent)
  await expect(page.locator(`[aria-label="Chargement…"]`)).toHaveCount(0, { timeout: 10_000 })
}

// ── G-F62-1 : lien instructions présent dans chaque dialog ───────────────────

test('G-F62-1 : lien instructions-link présent dans le dialog W-01', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-01')
  await expect(page.getByTestId('instructions-link-W-01')).toBeVisible()
  const href = await page.getByTestId('instructions-link-W-01').getAttribute('href')
  expect(href).toContain('/learning/W-01/instructions')
})

// ── G-F62-2 : W-01 theoretical → aucun bouton start ─────────────────────────

test('G-F62-2 : W-01 (theoretical) — aucun bouton start-btn', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-01')
  await expect(page.getByTestId('start-btn-W-01')).toHaveCount(0)
})

// ── G-F62-3 : W-02 practical avec caps [detection,prevention], pas de destination → cta_verify ───
// W-02 a required_capabilities=[detection,prevention] depuis F63 → hasRequiredCapabilities=true
// → getCtaType retourne 'cta_verify' → bouton présent (count=1)

test('G-F62-3 : W-02 (practical, avec caps) — bouton start-btn présent', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-02')
  await expect(page.getByTestId('start-btn-W-02')).toHaveCount(1)
})

// ── G-F62-4 : W-03 practical + caps, pas de destination → cta_verify ─────────

test('G-F62-4 : W-03 (practical + caps, no destination) — bouton cta_verify', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-03')
  // Le bouton peut être absent si les caps manquent (pas de WAF actif)
  // On vérifie soit le bouton, soit le message de caps manquantes
  const hasStart = await page.getByTestId('start-btn-W-03').count()
  const hasCaps = await page.getByTestId('caps-missing-W-03').count()
  expect(hasStart + hasCaps).toBeGreaterThan(0)
})

// ── G-F62-5 : W-07 practical + checkpoint → cta_prepare_navigate ou caps ─────

test('G-F62-5 : W-07 (practical + checkpoint) — bouton ou caps-missing présent', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-07')
  const hasStart = await page.getByTestId('start-btn-W-07').count()
  const hasCaps = await page.getByTestId('caps-missing-W-07').count()
  expect(hasStart + hasCaps).toBeGreaterThan(0)
  // Si bouton présent, vérifier que le label contient le label de destination
  if (hasStart > 0) {
    const btnText = await page.getByTestId('start-btn-W-07').textContent()
    expect(btnText).toContain('Studio')
  }
})

// ── G-F62-6 : W-08 practical + checkpoint + /rule-lab ────────────────────────

test('G-F62-6 : W-08 — bouton contient "Rule Lab" ou caps-missing présent', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-08')
  const hasStart = await page.getByTestId('start-btn-W-08').count()
  const hasCaps = await page.getByTestId('caps-missing-W-08').count()
  expect(hasStart + hasCaps).toBeGreaterThan(0)
  if (hasStart > 0) {
    const btnText = await page.getByTestId('start-btn-W-08').textContent()
    expect(btnText).toContain('Rule Lab')
  }
})

// ── G-F62-7 : W-09 practical + /benchmark → cta_verify_navigate ──────────────

test('G-F62-7 : W-09 — bouton contient "Benchmark" ou caps-missing présent', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-09')
  const hasStart = await page.getByTestId('start-btn-W-09').count()
  const hasCaps = await page.getByTestId('caps-missing-W-09').count()
  expect(hasStart + hasCaps).toBeGreaterThan(0)
  if (hasStart > 0) {
    const btnText = await page.getByTestId('start-btn-W-09').textContent()
    expect(btnText).toContain('Benchmark')
  }
})

// ── G-F62-8 : W-10 practical + /investigation + tab=playground ────────────────

test('G-F62-8 : W-10 — bouton contient "Playground" ou caps-missing présent', async ({ page }) => {
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-10')
  const hasStart = await page.getByTestId('start-btn-W-10').count()
  const hasCaps = await page.getByTestId('caps-missing-W-10').count()
  expect(hasStart + hasCaps).toBeGreaterThan(0)
  if (hasStart > 0) {
    const btnText = await page.getByTestId('start-btn-W-10').textContent()
    expect(btnText).toContain('Playground')
  }
})

// ── G-F62-9 : W-12 administrative → aucun bouton start ───────────────────────

test('G-F62-9 : W-12 (administrative) — aucun bouton start-btn', async ({ page }) => {
  await goToLearning(page)
  // W-12 est dans l'onglet Administration
  await page.getByTestId('tab-administration').click()
  await expect(page.getByTestId('workshop-W-12')).toBeVisible({ timeout: 5_000 })
  await openWorkshopDialog(page, 'W-12')
  await expect(page.getByTestId('start-btn-W-12')).toHaveCount(0)
})

// ── G-F62-10 : route /learning/{id}/instructions accessible ──────────────────

test('G-F62-10 : /learning/W-01/instructions accessible (read-only)', async ({ page }) => {
  await page.goto('/learning/W-01/instructions')
  await expect(page.getByTestId('instructions-view')).toBeVisible({ timeout: 10_000 })
  // Aucun bouton start-btn dans la vue instructions
  await expect(page.getByTestId('start-btn-W-01')).toHaveCount(0)
})

// ── G-F62-11 : Investigation ?tab=playground → onglet Playground actif ────────

test('G-F62-11 : /investigation?tab=playground → onglet Playground actif', async ({ page }) => {
  await page.goto('/investigation?tab=playground')
  await expect(page.getByTestId('tab-playground')).toBeVisible({ timeout: 10_000 })
  await expect(page.getByTestId('tab-playground')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByTestId('tab-analyse')).toHaveAttribute('aria-pressed', 'false')
})

// ── G-F62-12 : Investigation — tab invalide → onglet Analyse par défaut ────────

test('G-F62-12 : /investigation?tab=inexistant → onglet Analyse actif (défaut)', async ({ page }) => {
  await page.goto('/investigation?tab=inexistant')
  await expect(page.getByTestId('tab-analyse')).toBeVisible({ timeout: 10_000 })
  await expect(page.getByTestId('tab-analyse')).toHaveAttribute('aria-pressed', 'true')
})

// ── G-F62-PROT-1 : Atelier consultable même sans métadonnées F62 ──────────────

test('G-F62-PROT-1 : atelier sans nature reste consultable', async ({ page }) => {
  // W-02 n'a pas de destination_path → consultable, pas de navigation invalide
  await goToLearning(page)
  await openWorkshopDialog(page, 'W-02')
  // Le contenu markdown est chargé
  await expect(page.locator(`[id="workshop-desc-W-02"]`)).toBeVisible()
  // Pas de navigation non autorisée
  expect(page.url()).not.toContain('/rule-lab')
  expect(page.url()).not.toContain('/benchmark')
  expect(page.url()).not.toContain('/investigation')
})
