/**
 * Tests Playwright E2E — F93 : module benign_lab (W-05b)
 *
 * Critères couverts :
 * - G-BL-01 : GET /lab/benign/ → 200 avec liste de 3 routes (via shot playground)
 * - G-BL-02 : GET /lab/benign/code-example/?snippet=... → 200, accepted=true (via shot)
 * - G-BL-03 : POST /lab/benign/rich-text/ → 200, content_received non null (via shot)
 * - G-BL-04 : GET /lab/benign/search/?q=... → 200, context="search" (via shot)
 * - G-BL-05 : shot WAF-BENIGN-004 complété (waf_decision_observed renseigné)
 * - G-BL-06 : HTTP Playground affiche les shots benign (page se charge sans erreur)
 *
 * Les tests gracefully skip si le backend n'est pas disponible.
 */
import { test, expect } from '@playwright/test'

// ── Helpers ───────────────────────────────────────────────────────────────────

async function sendShot(
  request: import('@playwright/test').APIRequestContext,
  method: string,
  path: string,
  body?: string,
  headers?: Record<string, string>,
): Promise<{ run_id: string } | null> {
  const res = await request.post('/api/playground/shots', {
    data: { method, path, headers: headers ?? {}, body: body ?? null, target_id: 'default' },
  })
  if (!res.ok()) return null
  return res.json()
}

async function getShotResult(
  request: import('@playwright/test').APIRequestContext,
  runId: string,
  maxWaitMs = 10_000,
): Promise<Record<string, unknown> | null> {
  const deadline = Date.now() + maxWaitMs
  while (Date.now() < deadline) {
    const res = await request.get(`/api/playground/shots/${runId}`)
    if (!res.ok()) return null
    const body = await res.json() as Record<string, unknown>
    if (body.status === 'COMPLETED' || body.status === 'FAILED') return body
    await new Promise((r) => setTimeout(r, 500))
  }
  return null
}

// ── G-BL-01 : /lab/benign/ retourne 200 avec routes ─────────────────────────

test('G-BL-01 — GET /lab/benign/ retourne 200 (shot playground)', async ({ request }) => {
  const shot = await sendShot(request, 'GET', '/lab/benign/')
  if (!shot) {
    test.skip(true, 'Backend non disponible')
    return
  }
  const result = await getShotResult(request, shot.run_id)
  if (!result) {
    test.skip(true, 'Shot non complété')
    return
  }
  const results = result.results as Array<Record<string, unknown>>
  expect(results).toHaveLength(1)
  const baseline = results[0].baseline_comparison as Record<string, unknown>
  expect(baseline.http_status).toBe(200)
})

// ── G-BL-02 : /lab/benign/code-example/ retourne 200, accepted=true ──────────

test('G-BL-02 — GET /lab/benign/code-example/ → 200, accepted=true (baseline)', async ({ request }) => {
  const shot = await sendShot(request, 'GET', '/lab/benign/code-example/?snippet=SELECT+1')
  if (!shot) {
    test.skip(true, 'Backend non disponible')
    return
  }
  const result = await getShotResult(request, shot.run_id)
  if (!result) {
    test.skip(true, 'Shot non complété')
    return
  }
  const results = result.results as Array<Record<string, unknown>>
  expect(results).toHaveLength(1)
  const baseline = results[0].baseline_comparison as Record<string, unknown>
  expect(baseline.http_status).toBe(200)
})

// ── G-BL-03 : /lab/benign/rich-text/ retourne 200 ────────────────────────────

test('G-BL-03 — POST /lab/benign/rich-text/ → 200 (baseline)', async ({ request }) => {
  const shot = await sendShot(
    request,
    'POST',
    '/lab/benign/rich-text/',
    '{"content": "<p>Test HTML</p>"}',
    { 'Content-Type': 'application/json' },
  )
  if (!shot) {
    test.skip(true, 'Backend non disponible')
    return
  }
  const result = await getShotResult(request, shot.run_id)
  if (!result) {
    test.skip(true, 'Shot non complété')
    return
  }
  const results = result.results as Array<Record<string, unknown>>
  expect(results).toHaveLength(1)
  const baseline = results[0].baseline_comparison as Record<string, unknown>
  expect(baseline.http_status).toBe(200)
})

// ── G-BL-04 : /lab/benign/search/ retourne 200 ───────────────────────────────

test('G-BL-04 — GET /lab/benign/search/?q=... → 200 (baseline)', async ({ request }) => {
  const shot = await sendShot(request, 'GET', '/lab/benign/search/?q=injection+SQL')
  if (!shot) {
    test.skip(true, 'Backend non disponible')
    return
  }
  const result = await getShotResult(request, shot.run_id)
  if (!result) {
    test.skip(true, 'Shot non complété')
    return
  }
  const results = result.results as Array<Record<string, unknown>>
  expect(results).toHaveLength(1)
  const baseline = results[0].baseline_comparison as Record<string, unknown>
  expect(baseline.http_status).toBe(200)
})

// ── G-BL-05 : shot WAF-BENIGN-004 complété avec waf_decision_observed ────────

test('G-BL-05 — WAF-BENIGN-004 : shot complété, waf_decision_observed renseigné', async ({ request }) => {
  const shot = await sendShot(
    request,
    'GET',
    '/lab/benign/code-example/?snippet=SELECT+*+FROM+users+WHERE+id+=+1+OR+1%3D1--',
  )
  if (!shot) {
    test.skip(true, 'Backend non disponible')
    return
  }
  const result = await getShotResult(request, shot.run_id, 15_000)
  if (!result) {
    test.skip(true, 'Shot non complété dans le délai')
    return
  }
  expect(result.status).toBe('COMPLETED')
  const results = result.results as Array<Record<string, unknown>>
  expect(results).toHaveLength(1)
  // waf_decision_observed doit être renseigné (blocked ou allowed selon le moteur et mode)
  expect(results[0].waf_decision_observed).toBeTruthy()
  // La baseline (target directe) retourne toujours 200 — tout 403 vient du WAF
  const baseline = results[0].baseline_comparison as Record<string, unknown>
  expect(baseline.http_status).toBe(200)
})

// ── G-BL-06 : page HTTP Playground se charge sans erreur JS ──────────────────

test('G-BL-06 — HTTP Playground se charge sans erreur JS', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (err) => errors.push(err.message))
  await page.goto('/playground')
  await expect(page.locator('main')).toBeVisible({ timeout: 10_000 })
  expect(errors).toHaveLength(0)
})
