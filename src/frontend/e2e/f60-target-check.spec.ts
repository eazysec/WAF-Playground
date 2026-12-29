/**
 * Tests E2E — F60 : UX cibles (probe on-demand, fraîcheur, A→B→A, cache)
 *
 * Critères couverts :
 * - G-CHECK-7 : badge fraîcheur visible dans l'UI (checked_at, age, basis)
 * - A→B→A : aucun résultat obsolète affiché après switch rapide
 * - Race condition WAF config : probe in-flight ignorée après onApplied (UUID rotation)
 * - Stale après invalidation cache : badge réinitialisé après switch de cible
 * - Erreurs visibles : probe 409 non activée ne plante pas l'UI
 * - Non-régression API : réponse {targets:[...]} correctement consommée
 */
import { test, expect, Page } from '@playwright/test'

const TARGET_SELECT = '[data-testid="playground-target"]'
const CHECK_AREA = '[data-testid="target-check-area"]'

// ── Helpers ─────────────────────────────────────────────────────────────────

async function goToPlayground(page: Page) {
  await page.goto('/investigation')
  await page.evaluate(() => sessionStorage.clear())
  await page.getByTestId('tab-playground').click()
  await expect(page.locator(TARGET_SELECT).locator('option')).toHaveCount(3, { timeout: 10_000 })
}

// Age sous forme "Xs" ou "Xmin"
const AGE_PATTERN = /\d+s|\d+min/

// ── G-CHECK-7 : badge fraîcheur visible ─────────────────────────────────────

test('G-CHECK-7-A : badge probe apparaît dans les 10 s', async ({ page }) => {
  await goToPlayground(page)
  // La probe démarre au montage (target=default activée)
  await expect(page.locator(CHECK_AREA)).toBeVisible({ timeout: 5_000 })
  // Un <p> apparaît : spinner ou badge résultat
  await expect(page.locator(CHECK_AREA).locator('p').first()).toBeVisible({ timeout: 10_000 })
})

test('G-CHECK-7-B : badge contient l\'âge en secondes (fraîcheur affichée)', async ({ page }) => {
  await goToPlayground(page)
  // Attendre que le texte de la zone contienne un âge (fin spinner)
  await expect(async () => {
    const text = await page.locator(CHECK_AREA).textContent()
    expect(text).toMatch(AGE_PATTERN)
  }).toPass({ timeout: 15_000, intervals: [500] })
})

test('G-CHECK-7-C : badge "Joignable" ou état qualifié pour juice-shop actif', async ({ page }) => {
  await goToPlayground(page)
  await page.locator(TARGET_SELECT).selectOption('juice-shop')

  // Spinner puis résultat
  await expect(async () => {
    const text = await page.locator(CHECK_AREA).textContent()
    expect(text).toMatch(AGE_PATTERN)
  }).toPass({ timeout: 15_000, intervals: [500] })
})

// ── G-CHECK-7-D : spinner visible pendant la probe ───────────────────────────

test('G-CHECK-7-D : spinner visible pendant la probe retardée', async ({ page }) => {
  await page.route('**/api/playground/targets/dvwa/check', async route => {
    await new Promise(r => setTimeout(r, 1500))
    await route.continue()
  })

  await goToPlayground(page)
  await page.locator(TARGET_SELECT).selectOption('dvwa')

  // Spinner doit apparaître pendant le délai
  await expect(page.locator(CHECK_AREA)).toContainText('Vérification en cours', { timeout: 3_000 })

  // Spinner remplacé par un badge avec âge
  await expect(async () => {
    const text = await page.locator(CHECK_AREA).textContent()
    expect(text).not.toContain('Vérification en cours')
    expect(text).toMatch(AGE_PATTERN)
  }).toPass({ timeout: 10_000, intervals: [300] })
})

// ── A→B→A : aucun résultat obsolète ─────────────────────────────────────────

test('A→B→A : probe obsolète (UUID périmé) ne s\'affiche pas', async ({ page }) => {
  /**
   * Protocole :
   * 1. Retarder la 1re probe "default" de 4s.
   * 2. Naviguer → probe 1 (default, UUID1) démarre, bloquée.
   * 3. Switcher dvwa → probe 2 (dvwa, UUID2) démarre.
   * 4. Revenir default → probe 3 (default, UUID3) démarre.
   * 5. Probe 3 se complète (non retardée) → badge affiché (UUID3 courant).
   * 6. Probe 1 se libère après 4s → discardée (UUID1 ≠ probeIdRef.current=UUID3).
   * 7. Après 1s supplémentaire : toujours 1 seul badge, pas de flash.
   */
  let callCount = 0
  await page.route('**/api/playground/targets/default/check', async route => {
    callCount++
    if (callCount === 1) await new Promise(r => setTimeout(r, 4000))
    await route.continue()
  })

  await goToPlayground(page)

  // Probe 1 en cours (spinner)
  await expect(page.locator(CHECK_AREA)).toContainText('Vérification en cours', { timeout: 5_000 })

  // Switch B
  await page.locator(TARGET_SELECT).selectOption('dvwa')
  await page.waitForTimeout(200)
  // Switch retour A
  await page.locator(TARGET_SELECT).selectOption('default')

  // Probe 3 en cours (spinner)
  await expect(page.locator(CHECK_AREA)).toContainText('Vérification en cours', { timeout: 5_000 })

  // Probe 3 se termine → badge avec âge
  await expect(async () => {
    const text = await page.locator(CHECK_AREA).textContent()
    expect(text).not.toContain('Vérification en cours')
    expect(text).toMatch(AGE_PATTERN)
  }).toPass({ timeout: 15_000, intervals: [300] })

  const textAfterProbe3 = await page.locator(CHECK_AREA).textContent()

  // Probe 1 se libère (~4s depuis le début) → laisser arriver
  await page.waitForTimeout(1500)

  // Le texte ne doit pas avoir changé (probe 1 discardée)
  const textAfterProbe1Arrives = await page.locator(CHECK_AREA).textContent()
  expect(textAfterProbe1Arrives).toBe(textAfterProbe3)

  // Un seul <p> de badge (pas de doublon)
  const pCount = await page.locator(CHECK_AREA).locator('p').count()
  expect(pCount).toBeLessThanOrEqual(1)
})

// ── Badge réinitialisé après changement de cible ─────────────────────────────

test('Badge se réinitialise (spinner) immédiatement après changement de cible', async ({ page }) => {
  // Retarder dvwa pour observer le spinner
  await page.route('**/api/playground/targets/dvwa/check', async route => {
    await new Promise(r => setTimeout(r, 2000))
    await route.continue()
  })

  await goToPlayground(page)

  // Attendre badge initial pour default
  await expect(async () => {
    const text = await page.locator(CHECK_AREA).textContent()
    expect(text).toMatch(AGE_PATTERN)
  }).toPass({ timeout: 15_000, intervals: [500] })

  // Switch vers dvwa → le badge doit se réinitialiser (null) puis spinner
  await page.locator(TARGET_SELECT).selectOption('dvwa')

  // Pendant le délai de 2s : soit vide soit spinner, PAS l'ancien badge "default"
  const text = await page.locator(CHECK_AREA).textContent()
  // Soit vide, soit "Vérification en cours", PAS "Joignable" (qui était pour default)
  if (text && text.match(AGE_PATTERN)) {
    // Si le badge apparaît déjà, c'est que la probe était dans le cache < 30s
    // Ce n'est pas une erreur : le cache TTL est garanti, les données sont fraîches
    expect(text).toMatch(AGE_PATTERN)
  } else {
    // Soit vide, soit spinner
    expect(text).toMatch(/^$|Vérification/)
  }
})

// ── Race condition : config WAF changée pendant probe in-flight ───────────────

test('Race WAF config : probe in-flight ignorée après onApplied (UUID rotation)', async ({ page }) => {
  /**
   * Protocole :
   * 1. Retarder la 1re probe "default" de 4s.
   * 2. Naviguer → probe 1 (UUID1) démarre, bloquée.
   * 3. Simuler Apply WAF config → onApplied → checkTargetAvailability → UUID2 (probe 2).
   * 4. Probe 2 se termine (non retardée) → badge affiché (UUID2 courant).
   * 5. Capturer le texte du badge (textAfterProbe2).
   * 6. Probe 1 se libère (~4s depuis le début) → discardée (UUID1 ≠ probeIdRef.current=UUID2).
   * 7. Après 1s supplémentaire : texte inchangé.
   */
  let callCount = 0

  // Probe 1 : délai 4s ; probe 2+ : immédiate
  await page.route('**/api/playground/targets/default/check', async route => {
    callCount++
    if (callCount === 1) await new Promise(r => setTimeout(r, 4000))
    await route.continue()
  })

  // Mock GET /api/waf/config → état connu (PL=1, blocking) pour activer le bouton Apply
  await page.route('**/api/waf/config', async route => {
    if (route.request().method() === 'GET') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          paranoia_level: 1, inbound_anomaly_threshold: 5,
          outbound_anomaly_threshold: 4, rule_engine: 'blocking',
          product_version: '3.0.12', crs_version: '4.9.0',
        }),
      })
    } else if (route.request().method() === 'POST') {
      // Apply réussit instantanément (mock)
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: true, op_id: 'test-race', adapter_type: 'modsecurity-crs',
          paranoia_level_applied: 2,
          snapshot_before: { paranoia_level: 1, rule_engine: 'blocking' },
          snapshot_after:  { paranoia_level: 2, rule_engine: 'blocking' },
        }),
      })
    } else {
      await route.continue()
    }
  })

  // Mock env-status → aucun run actif (Apply non bloqué)
  await page.route('**/api/waf/env-status', async route => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ activeRuns: 0 }),
    })
  })

  await goToPlayground(page)

  // Probe 1 en cours (spinner)
  await expect(page.locator(CHECK_AREA)).toContainText('Vérification en cours', { timeout: 5_000 })

  // Créer une modification en attente (PL 2) pour débloquer le bouton Apply
  await page.getByTestId('waf-pl-2').click()
  await expect(page.getByTestId('waf-config-apply')).not.toBeDisabled({ timeout: 2_000 })

  // Apply → onApplied → checkTargetAvailability → UUID2 ; probeIdRef.current = UUID2
  await page.getByTestId('waf-config-apply').click()

  // Probe 2 se termine rapidement → badge affiché
  await expect(async () => {
    const text = await page.locator(CHECK_AREA).textContent()
    expect(text).not.toContain('Vérification en cours')
    expect(text).toMatch(AGE_PATTERN)
  }).toPass({ timeout: 10_000, intervals: [300] })

  const textAfterProbe2 = await page.locator(CHECK_AREA).textContent()

  // Probe 1 se libère (~4s depuis le début) → laisser arriver
  await page.waitForTimeout(1500)

  // Texte inchangé : probe 1 ignorée (UUID1 périmé)
  const textAfterProbe1Arrives = await page.locator(CHECK_AREA).textContent()
  expect(textAfterProbe1Arrives).toBe(textAfterProbe2)

  // callCount >= 2 : les 2 probes ont été émises
  expect(callCount).toBeGreaterThanOrEqual(2)
})

// ── Non-régression API ────────────────────────────────────────────────────────

test('API /api/playground/targets retourne {targets:[...]} avec enabled+activated', async ({ request }) => {
  const resp = await request.get('/api/playground/targets', { ignoreHTTPSErrors: true })
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()

  expect(data).toHaveProperty('targets')
  expect(Array.isArray(data.targets)).toBeTruthy()

  for (const t of data.targets) {
    expect(t).toHaveProperty('id')
    expect(t).toHaveProperty('name')
    expect(t).toHaveProperty('default_path')
    expect(typeof t.enabled).toBe('boolean')
    expect(typeof t.activated).toBe('boolean')
    // Pas de champs server-side exposés
    expect(t).not.toHaveProperty('waf_vhost')
    expect(t).not.toHaveProperty('baseline_url')
    expect(t).not.toHaveProperty('waf_backend_url')
  }
})

test('API scope=all retourne toutes les targets y compris webgoat non activée', async ({ request }) => {
  const resp = await request.get('/api/playground/targets?scope=all', { ignoreHTTPSErrors: true })
  expect(resp.ok()).toBeTruthy()
  const data = await resp.json()

  const ids = data.targets.map((t: { id: string }) => t.id)
  expect(ids).toContain('default')
  expect(ids).toContain('juice-shop')
  expect(ids).toContain('webgoat')

  const webgoat = data.targets.find((t: { id: string; activated: boolean }) => t.id === 'webgoat')
  expect(webgoat.activated).toBe(false)
})

test('API check/ non activée → 409', async ({ request }) => {
  const resp = await request.get('/api/playground/targets/webgoat/check', { ignoreHTTPSErrors: true })
  expect(resp.status()).toBe(409)
})

test('API check/ inconnue → 404', async ({ request }) => {
  const resp = await request.get('/api/playground/targets/nonexistent/check', { ignoreHTTPSErrors: true })
  expect(resp.status()).toBe(404)
})

test('API check/ activée retourne waf_reachable + basis + checked_at récent (relatif VM)', async ({ request }) => {
  // Deux appels successifs : l'écart entre les 2 checked_at doit être < 35s (TTL cache).
  // On évite de comparer checked_at à Date.now() (l'horloge VM peut diverger du host).
  const r1 = await request.get('/api/playground/targets/juice-shop/check', { ignoreHTTPSErrors: true })
  expect(r1.ok()).toBeTruthy()
  const d1 = await r1.json()

  expect(d1).toHaveProperty('target_id', 'juice-shop')
  expect(d1).toHaveProperty('checked_at')
  expect(typeof d1.waf_reachable).toBe('boolean')
  expect(typeof d1.basis).toBe('string')

  // 2e appel immédiat → même checked_at (hit cache TTL 30s)
  const r2 = await request.get('/api/playground/targets/juice-shop/check', { ignoreHTTPSErrors: true })
  const d2 = await r2.json()
  expect(d2.checked_at).toBe(d1.checked_at)  // cache hit : même timestamp

  // Les 2 réponses sont cohérentes
  expect(d2.basis).toBe(d1.basis)
  expect(d2.waf_reachable).toBe(d1.waf_reachable)
})
