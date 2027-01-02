/**
 * Tests E2E — FAQ : Page Aide et dépannage
 *
 * Critères couverts :
 * - G-FAQ-01 : lien /help visible dans la sidebar (section basse)
 * - G-FAQ-02 : liste vide gracieuse (aucun article visible dans le lab vierge)
 * - G-FAQ-03 : article affiché (dépend de la présence d'un article sur la VM)
 * - G-FAQ-04 : recherche filtre les résultats
 *
 * G-FAQ-02/03/04 s'adaptent à l'état du répertoire learning/faq/ :
 * - Si aucun article : G-FAQ-02 PASS, G-FAQ-03/04 skippés
 * - Si articles présents : G-FAQ-02 non applicable, G-FAQ-03/04 testés
 *
 * Note G-FAQ-03 : l'article FAQ-DEPLOY-001 doit être présent dans learning/faq/
 * lors de la qualification VM (créé en Phase 2).
 */
import { test, expect, Page } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function goToHelp(page: Page) {
  await page.goto('/help')
  // Attendre que la page se charge (spinner ou contenu)
  await expect(page.getByTestId('help-page')).toBeVisible({ timeout: 15_000 })
}

async function getArticleCount(page: Page): Promise<number> {
  // Attendre la fin du chargement : soit liste vide, soit articles présents
  await page.waitForFunction(
    () => {
      const empty = document.querySelector('[data-testid="help-empty"]')
      const articles = document.querySelectorAll('[data-testid="help-article-list"] [data-testid^="help-article-"]')
      return empty !== null || articles.length > 0
    },
    { timeout: 10_000 },
  )
  return page.locator('[data-testid="help-article-list"] [data-testid^="help-article-"]').count()
}

// ── G-FAQ-01 : lien /help visible dans la sidebar ────────────────────────────

test('G-FAQ-01 — lien /help présent dans la sidebar (section basse)', async ({ page }) => {
  await page.goto('/')
  const helpLink = page.getByTestId('sidebar-help-link')
  await expect(helpLink).toBeVisible({ timeout: 10_000 })
  const href = await helpLink.getAttribute('href')
  expect(href).toBe('/help')
})

test('G-FAQ-01b — section séparée (border-t) présente dans la sidebar', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByTestId('sidebar-help-section')).toBeVisible({ timeout: 10_000 })
})

test('G-FAQ-01c — clic sur le lien /help navigue vers la page aide', async ({ page }) => {
  await page.goto('/')
  await page.getByTestId('sidebar-help-link').click()
  await expect(page.getByTestId('help-page')).toBeVisible({ timeout: 10_000 })
  expect(page.url()).toContain('/help')
})

// ── G-FAQ-02 : liste vide gracieuse ──────────────────────────────────────────

test('G-FAQ-02 — liste vide : message gracieux (aucun article présent)', async ({ page }) => {
  await goToHelp(page)
  const count = await getArticleCount(page)
  if (count > 0) {
    test.skip(true, `${count} article(s) présent(s) — G-FAQ-02 ne s'applique pas`)
    return
  }
  // Vérifier l'état vide gracieux : message d'absence, pas d'erreur
  await expect(page.getByTestId('help-empty')).toBeVisible()
  // Pas de message d'erreur réseau
  await expect(page.getByTestId('help-load-error')).toHaveCount(0)
})

// ── G-FAQ-03 : article affiché ───────────────────────────────────────────────

test('G-FAQ-03 — article affiché : clic sélectionne et charge le contenu', async ({ page }) => {
  await goToHelp(page)
  const count = await getArticleCount(page)
  if (count === 0) {
    test.skip(true, 'Aucun article présent — G-FAQ-03 ne s\'applique pas')
    return
  }
  // Cliquer sur le premier article de la liste
  const firstArticle = page.locator('[data-testid="help-article-list"] [data-testid^="help-article-"]').first()
  await firstArticle.click()
  // Panneau de contenu visible
  await expect(page.getByTestId('help-article-view')).toBeVisible({ timeout: 10_000 })
  // Spinner de chargement article absent (chargement terminé)
  await expect(page.getByTestId('help-article-loading')).toHaveCount(0, { timeout: 10_000 })
  // Pas d'erreur de chargement article
  await expect(page.getByTestId('help-article-error')).toHaveCount(0)
})

test('G-FAQ-03b — article FAQ-DEPLOY-001 : contenu Markdown affiché (qualification VM)', async ({ page }) => {
  // Ce test est spécifique à la qualification VM où FAQ-DEPLOY-001 doit être présent.
  await goToHelp(page)
  await getArticleCount(page)  // attendre que la liste soit chargée
  const deployArticle = page.getByTestId('help-article-FAQ-DEPLOY-001')
  const isPresent = await deployArticle.count()
  if (isPresent === 0) {
    test.skip(true, 'FAQ-DEPLOY-001 absent — ce test est réservé à la qualification VM Phase 2')
    return
  }
  await deployArticle.click()
  await expect(page.getByTestId('help-article-view')).toBeVisible({ timeout: 10_000 })
  await expect(page.getByTestId('help-article-loading')).toHaveCount(0, { timeout: 10_000 })
  // Le contenu Markdown doit contenir au moins un élément rendu
  const content = page.getByTestId('help-article-view')
  await expect(content).not.toBeEmpty()
})

// ── G-FAQ-04 : recherche filtre les résultats ─────────────────────────────────

test('G-FAQ-04 — recherche : saisie filtre la liste des articles', async ({ page }) => {
  await goToHelp(page)
  const count = await getArticleCount(page)
  if (count === 0) {
    test.skip(true, 'Aucun article présent — G-FAQ-04 ne s\'applique pas')
    return
  }
  const searchInput = page.getByTestId('help-search-input')
  await expect(searchInput).toBeVisible()
  // Saisir une chaîne qui ne correspond à rien
  await searchInput.fill('xxxxxnotfound99999')
  // La liste doit afficher 0 résultat ou le message vide-recherche
  await page.waitForFunction(
    () => {
      const empty = document.querySelector('[data-testid="help-empty"]')
      const articles = document.querySelectorAll('[data-testid="help-article-list"] [data-testid^="help-article-"]')
      return empty !== null || articles.length === 0
    },
    { timeout: 5_000 },
  )
  const afterCount = await page.locator('[data-testid="help-article-list"] [data-testid^="help-article-"]').count()
  expect(afterCount).toBe(0)
})

// ── G-FAQ-05 : panneau droit vide — pas de doublon du sous-titre ──────────────

test('G-FAQ-05 — panneau vide : le sous-titre de la page ne figure pas dans le panneau droit', async ({ page }) => {
  await goToHelp(page)
  // Aucun article sélectionné : le prompt d'invite est visible
  await expect(page.getByTestId('help-select-prompt')).toBeVisible({ timeout: 10_000 })
  // Le sous-titre "Solutions aux problèmes courants du laboratoire." est déjà
  // affiché dans le PageHeader : il ne doit PAS apparaître une 2e fois dans le panneau.
  const prompt = page.getByTestId('help-select-prompt')
  await expect(prompt).not.toContainText('Solutions aux problèmes courants du laboratoire')
})

// ── G-FAQ-06 : filtre domaine ─────────────────────────────────────────────────

test('G-FAQ-06 — filtre domaine : select réduit la liste aux articles du domaine', async ({ page }) => {
  await goToHelp(page)
  const totalCount = await getArticleCount(page)
  if (totalCount === 0) {
    test.skip(true, 'Aucun article présent — G-FAQ-06 ne s\'applique pas')
    return
  }

  const domainSelect = page.getByTestId('help-filter-domain-select')
  await expect(domainSelect).toBeVisible({ timeout: 5_000 })

  // Récupérer la première option disponible (hors "Tous les domaines")
  const options = await domainSelect.locator('option').all()
  if (options.length <= 1) {
    test.skip(true, 'Aucun domaine disponible dans le select')
    return
  }
  const firstDomainValue = await options[1].getAttribute('value')
  if (!firstDomainValue) return

  // Sélectionner ce domaine
  await domainSelect.selectOption(firstDomainValue)

  // La liste doit se réduire (ou rester entière si tous les articles sont dans ce domaine)
  await page.waitForFunction(
    () => {
      const empty = document.querySelector('[data-testid="help-empty"]')
      const articles = document.querySelectorAll('[data-testid="help-article-list"] [data-testid^="help-article-"]')
      return empty !== null || articles.length > 0
    },
    { timeout: 5_000 },
  )
  const filteredCount = await page.locator('[data-testid="help-article-list"] [data-testid^="help-article-"]').count()
  expect(filteredCount).toBeLessThanOrEqual(totalCount)

  // Réinitialiser
  await domainSelect.selectOption('')
})

test('G-FAQ-04b — recherche : vider le champ restaure la liste complète', async ({ page }) => {
  await goToHelp(page)
  const count = await getArticleCount(page)
  if (count === 0) {
    test.skip(true, 'Aucun article présent — G-FAQ-04b ne s\'applique pas')
    return
  }
  const searchInput = page.getByTestId('help-search-input')
  // Filtrer puis vider
  await searchInput.fill('xxxxxnotfound99999')
  await searchInput.fill('')
  // Après effacement, on retrouve tous les articles
  await page.waitForFunction(
    (expectedCount: number) => {
      const articles = document.querySelectorAll('[data-testid="help-article-list"] [data-testid^="help-article-"]')
      return articles.length === expectedCount
    },
    count,
    { timeout: 5_000 },
  )
  const restoredCount = await page.locator('[data-testid="help-article-list"] [data-testid^="help-article-"]').count()
  expect(restoredCount).toBe(count)
})
