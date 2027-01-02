/**
 * Tests E2E — F104 : Qualification corpus déclaratif
 *
 * Groupe A — Tests permanents (état post-retrait des fichiers temporaires) :
 *   F104-2 : QF-01 absent de l'onglet Expérimentation
 *   F104-6 : REF-01 v1.1 — colonnes non dupliquées
 *   F104-7 : POST /start REF-01 — retourne ok, pas de checkpoint
 *   F104-8 : /scenarios retourne exactement N scénarios (autoréférentiel)
 *   F104-9 : REF-01 accessible dans l'onglet Administration
 *
 * Groupe B — Tests exécutés DURANT la qualification (phase 5, 2027-01-02),
 *   documentés PASS dans test-results/T-F104-qualification-extensibilite-20270102.md.
 *   Ils échouent après retrait des fichiers temporaires — comportement attendu.
 *   F104-1 : QF-01 visible onglet Administration
 *   F104-3 : QF-01 aucun bouton start
 *   F104-4 : WAF-TEST-001 visible dans /scenarios
 *   F104-5 : API /api/scenarios retourne WAF-TEST-001, total ≥ 23
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function goToLearning(page: Page, tab?: 'experimentation' | 'administration') {
  await page.goto('/learning')
  await page.evaluate(() => localStorage.removeItem('waf-learning-tab'))
  await page.reload()
  // Onglet Expérimentation par défaut — attendre la liste visible
  await expect(page.getByTestId('workshop-list')).toBeVisible({ timeout: 15_000 })
  if (tab === 'administration') {
    // Le tab utilise data-testid="tab-administration" (pas un role tab)
    await page.getByTestId('tab-administration').click()
    // Attendre la section admin
    await expect(page.getByTestId('admin-workshops-section')).toBeVisible({ timeout: 10_000 })
  }
}

// ── F104-1 : QF-01 visible sous l'onglet Administration ──────────────────────

test('F104-1 : QF-01 visible sous onglet Administration', async ({ page }) => {
  await goToLearning(page, 'administration')
  const qfBtn = page.getByTestId('consult-btn-QF-01')
  await expect(qfBtn).toBeVisible({ timeout: 10_000 })
})

// ── F104-2 : QF-01 absent de l'onglet Expérimentation ────────────────────────

test('F104-2 : QF-01 absent de l\'onglet Expérimentation', async ({ page }) => {
  await goToLearning(page, 'experimentation' as any)
  // Rester sur le tab Expérimentation par défaut
  const qfBtn = page.getByTestId('consult-btn-QF-01')
  await expect(qfBtn).toHaveCount(0)
})

// ── F104-3 : QF-01 aucun bouton Démarrer (nature administrative) ──────────────

test('F104-3 : QF-01 — aucun bouton start (nature administrative)', async ({ page }) => {
  await goToLearning(page, 'administration')
  await page.getByTestId('consult-btn-QF-01').click()
  await expect(page.locator('[aria-label="Chargement…"]')).toHaveCount(0, { timeout: 10_000 })
  // Aucun bouton start pour nature administrative (ctaType = null)
  await expect(page.getByTestId('start-btn-QF-01')).toHaveCount(0)
  // Le dialog est bien ouvert (titre visible)
  await expect(page.getByRole('dialog')).toBeVisible()
})

// ── F104-4 : WAF-TEST-001 visible dans /scenarios ────────────────────────────

test('F104-4 : WAF-TEST-001 visible dans /scenarios', async ({ page }) => {
  await page.goto('/scenarios')
  // Attendre qu'un élément de scénario soit visible (pas networkidle — polling actif)
  await expect(page.getByText('WAF-TEST-001')).toBeVisible({ timeout: 15_000 })
})

// ── F104-5 : /scenarios retourne au moins 23 entrées ─────────────────────────

test('F104-5 : API /api/scenarios retourne WAF-TEST-001', async ({ request }) => {
  const resp = await request.get('/api/scenarios')
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()
  const ids = data.items.map((i: { id: string }) => i.id)
  expect(ids).toContain('WAF-TEST-001')
  expect(data.total).toBeGreaterThanOrEqual(23)
})

// ── F104-6 : REF-01 accessible et version 1.1 ────────────────────────────────

test('F104-6 : API /api/learning/workshops/REF-01 retourne version 1.1', async ({ request }) => {
  const resp = await request.get('/api/learning/workshops/REF-01')
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()
  expect(data.id).toBe('REF-01')
  expect(data.workspace).toBe('administration')
  // Le contenu ne duplique plus les colonnes Catégorie, Classification, Difficulté, Titre
  const content: string = data.content_md || ''
  expect(content).toContain('Ce qu\'il teste')
  expect(content).toContain('Ateliers')
  // Les colonnes supprimées ne doivent plus être dans l'en-tête du tableau
  expect(content).not.toContain('| Catégorie |')
  expect(content).not.toContain('| Classification |')
  expect(content).not.toContain('| Difficulté |')
})

// ── F104-7 : POST /start pour REF-01 — route accessible, sans effet de bord ──

test('F104-7 : POST /start pour REF-01 — retourne ok sans erreur', async ({ request }) => {
  const resp = await request.post('/api/learning/workshops/REF-01/start')
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()
  expect(data.ok).toBe(true)
  // Pas de checkpoint restauré (requires_checkpoint: false)
  expect(data.checkpoint_restored).toBeFalsy()
})

// ── F104-8 : /api/scenarios retourne exactement N scénarios (autoréférentiel) ─
// Test permanent : valide l'API sans dépendre d'un nombre figé.
// N = total retourné par l'API — cohérence interne uniquement.

test('F104-8 : API /api/scenarios retourne un corpus cohérent (total > 0, IDs uniques)', async ({ request }) => {
  const resp = await request.get('/api/scenarios')
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()
  expect(data.total).toBeGreaterThan(0)
  const ids = data.items.map((i: { id: string }) => i.id)
  // Pas de doublon
  expect(new Set(ids).size).toBe(ids.length)
  // Chaque ID respecte le format WAF-CAT-NNN
  ids.forEach((id: string) => expect(id).toMatch(/^WAF-[A-Z]+-\d+$/))
  // total déclaré = nombre d'items retournés
  expect(data.total).toBe(ids.length)
})

// ── F104-9 : REF-01 accessible dans l'onglet Administration ──────────────────

test('F104-9 : REF-01 accessible dans l\'onglet Administration', async ({ page }) => {
  await goToLearning(page, 'administration')
  const refBtn = page.getByTestId('consult-btn-REF-01')
  await expect(refBtn).toBeVisible({ timeout: 10_000 })
})
