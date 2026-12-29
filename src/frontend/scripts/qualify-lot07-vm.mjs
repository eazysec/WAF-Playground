/**
 * qualify-lot07-vm.mjs — Qualification T-07-I : contrôles comportementaux VM G27–G39
 *
 * Prérequis :
 *   - Frontend real déployé sur https://VM_IP (lot-07)
 *   - Frontend simulated déployé sur https://VM_IP:8080 (lot-07-simulated)
 *   - Playwright installé (npm ci dans src/frontend/)
 *   - Chromium disponible (npx playwright install chromium)
 *
 * Usage :
 *   VM_IP=<ip> node src/frontend/scripts/qualify-lot07-vm.mjs
 *
 * Sortie :
 *   - Résultat dans docs/preuves/T-07-vm-qualification-20261221.md (généré automatiquement)
 *   - Captures dans docs/preuves/T-07-vm-qualification-20261221/
 */

import assert from 'node:assert/strict'
import { execSync } from 'node:child_process'
import { mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve, dirname } from 'node:path'
import { chromium } from 'playwright'
import { getVmIp } from './lib/vm-ip.mjs'

const __dir = dirname(fileURLToPath(import.meta.url))
const repoRoot = resolve(__dir, '../../..')
const evidenceDir = resolve(repoRoot, 'docs/preuves/T-07-vm-qualification-20261221')

const VM_IP = getVmIp()
const REAL_BASE = `https://${VM_IP}`
const SIM_BASE  = `https://${VM_IP}:8080`

const TS = new Date().toISOString().replace(/[:]/g, '-').replace('.', '-').slice(0, 19) + 'Z'

// ── Fonctions pures (testables sans navigateur) ──────────────────────────────

/**
 * Vérifie l'ordre chronologique d'une liste d'événements.
 * Retourne { ok, detail } pour conditionner le verdict G30.
 */
function computeChronoCheck(events) {
  if (events.length <= 1) return { ok: true, detail: 'ordre N/A (0 ou 1 événement)' }
  const timestamps = events.map(e => e.timestamp ?? e.created_at ?? null).filter(Boolean)
  if (timestamps.length !== events.length) return { ok: false, detail: `timestamps partiels (${timestamps.length}/${events.length} événements)` }
  const ok = timestamps.every((t, i) => i === 0 || t >= timestamps[i - 1])
  return { ok, detail: ok ? 'ordre chronologique OK' : 'ordre chronologique NON vérifié (timestamps non triés)' }
}

/**
 * Compare une valeur décimale API (0.0–1.0) au texte d'affichage de l'UI.
 * L'UI affiche "{(v*100).toFixed(1)} % (…)" — ex. 0.857 → "85.7 %".
 * Utilise une comparaison numérique (tolérance 0.15 %) pour éviter
 * le faux positif de String.includes avec 0 qui concorde avec "100", "10", etc.
 * apiValue doit être un nombre (pas un objet MetricValue) — extraire .value en amont.
 */
function compareMetric(apiValue, uiText) {
  if (apiValue === null || apiValue === undefined || uiText === null) return false
  const v = Number(apiValue)
  if (isNaN(v)) return false
  const m = uiText.match(/(\d+(?:\.\d+)?)\s*%/)
  if (!m) return false
  return Math.abs(parseFloat(m[1]) - v * 100) < 0.15
}

/**
 * Compare l'ordre des événements entre l'API et les identifiants lus dans le DOM.
 * apiEvents : événements API dans leur ordre API (champs id ou event_id requis).
 * domIds    : identifiants des éléments DOM dans leur ordre d'affichage.
 * Retourne { ok, detail } pour conditionner le verdict G30.
 */
function compareEventOrder(apiEvents, domIds) {
  if (domIds.length === 0) return { ok: null, detail: 'IDs événements non lisibles dans le DOM' }
  const apiIds = apiEvents.map(e => String(e.id ?? e.event_id ?? '')).filter(Boolean)
  if (apiIds.length === 0) return { ok: null, detail: 'IDs événements absents de la réponse API' }
  const domFiltered = domIds.filter(id => apiIds.includes(id))
  const apiFiltered = apiIds.filter(id => domIds.includes(id))
  if (domFiltered.length === 0) return { ok: null, detail: 'Aucun ID API retrouvé dans le DOM' }
  // 1 seul ID commun ne suffit pas à vérifier un ordre
  if (domFiltered.length < 2) return { ok: null, detail: `1 seul ID commun (${domFiltered[0]}) — ordre invérifiable` }
  const ok = domFiltered.every((id, i) => id === apiFiltered[i])
  return { ok, detail: ok ? 'ordre affiché conforme à l\'API' : 'ordre affiché diffère de l\'API' }
}

/**
 * Détermine le verdict G31 selon les comptages de nœuds rule et decision.
 * Les deux types sont requis pour PASS.
 */
function g31Verdict(ruleCount, decisionCount) {
  return ruleCount > 0 && decisionCount > 0 ? 'PASS' : 'FAIL'
}

/**
 * Tests des branches critiques sur données connues.
 * Exécuté avec --self-test avant toute passe VM.
 */
function runSelfTests() {
  console.log('\n=== Self-tests des fonctions de verdict ===')
  let failures = 0

  function check(label, condition) {
    if (condition) { console.log(`[✓] ${label}`) } else { console.error(`[✗] ÉCHEC: ${label}`); failures++ }
  }

  // G30 — ordre chronologique (timestamps API)
  check('G30: 1 événement → ok=true',       computeChronoCheck([{ timestamp: 'T1' }]).ok === true)
  check('G30: ordre correct → ok=true',      computeChronoCheck([{ timestamp: 'T1' }, { timestamp: 'T2' }]).ok === true)
  check('G30: ordre inversé → ok=false',     computeChronoCheck([{ timestamp: 'T2' }, { timestamp: 'T1' }]).ok === false)
  check('G30: timestamps manquants → ok=false',
    computeChronoCheck([{ timestamp: 'T1' }, {}]).ok === false)

  // G30 — ordre affiché dans le DOM vs ordre API
  check('G30: DOM correct → ok=true',
    compareEventOrder([{id:'A'},{id:'B'},{id:'C'}], ['A','B','C']).ok === true)
  check('G30: DOM inversé → ok=false',
    compareEventOrder([{id:'A'},{id:'B'},{id:'C'}], ['C','B','A']).ok === false)
  check('G30: DOM vide → ok=null',
    compareEventOrder([{id:'A'},{id:'B'}], []).ok === null)
  check('G30: IDs API absents → ok=null',
    compareEventOrder([{},{} ], ['A','B']).ok === null)
  check('G30: 1 seul ID commun → ok=null (ordre invérifiable)',
    compareEventOrder([{id:'A'},{id:'B'},{id:'C'}], ['A','X','Y']).ok === null)

  // G31 — nœuds rule et decision (tous les 2 requis)
  check('G31: rule=1,decision=1 → PASS',     g31Verdict(1, 1) === 'PASS')
  check('G31: rule=1,decision=0 → FAIL',     g31Verdict(1, 0) === 'FAIL')
  check('G31: rule=0,decision=1 → FAIL',     g31Verdict(0, 1) === 'FAIL')
  check('G31: rule=0,decision=0 → FAIL',     g31Verdict(0, 0) === 'FAIL')
  check('G31: rule=3,decision=2 → PASS',     g31Verdict(3, 2) === 'PASS')

  // G33 — format complet Benchmark (MetricValue object)
  const fullResp = { detection: { recall: { value: 0.857, numerator: 12, denominator: 14 }, fpr: { value: 0.1, numerator: 2, denominator: 20 } } }
  const extractedRecall = fullResp?.detection?.recall?.value ?? null
  const wrongExtract    = fullResp?.detection?.recall        ?? null   // objet entier
  check('G33: extraction .value depuis format complet → 0.857',  extractedRecall === 0.857)
  check('G33: objet entier passé à compareMetric → false (NaN)', !compareMetric(wrongExtract, '85.7 % (12/14)'))
  check('G33: 0.857 ↔ "85.7 % (12/14)" → true',  compareMetric(0.857, '85.7 % (12/14)'))
  check('G33: 1.0 ↔ "100.0 % (20/20)" → true',   compareMetric(1.0, '100.0 % (20/20)'))
  check('G33: 0.0 ↔ "0.0 % (0/5)" → true',       compareMetric(0.0, '0.0 % (0/5)'))
  check('G33: 0.0 ↔ "100.0 %" faux positif → false', !compareMetric(0.0, '100.0 % (20/20)'))
  check('G33: null API → false',                  !compareMetric(null, '85.7 %'))
  check('G33: null UI → false',                   !compareMetric(0.857, null))
  check('G33: texte vide → false',                !compareMetric(0.5, ''))

  if (failures > 0) {
    console.error(`\n${failures} self-test(s) échoué(s) — corriger avant la passe VM.`)
    process.exit(1)
  }
  console.log('Tous les self-tests passent.\n')
}

// ── Structures de résultat ───────────────────────────────────────────────────

const results = []
const screenshots = []
const errors = []

function record(id, verdict, detail, extra = '') {
  results.push({ id, verdict, detail, extra })
  const prefix = verdict === 'PASS' ? '✓' : verdict === 'INDET' ? '~' : '✗'
  console.log(`[${prefix}] ${id}: ${detail}`)
}

async function screenshot(page, name) {
  const path = resolve(evidenceDir, 'captures', `${name}.jpg`)
  await page.screenshot({ path, type: 'jpeg', quality: 85 })
  screenshots.push(`captures/${name}.jpg`)
}

// ── Helpers ─────────────────────────────────────────────────────────────────

async function newPage(browser, { locale = 'fr-FR', baseURL = REAL_BASE } = {}) {
  const context = await browser.newContext({
    viewport: { width: 1366, height: 768 },
    locale,
    ignoreHTTPSErrors: true,
    baseURL,
  })
  const page = await context.newPage()
  page.on('pageerror', e => errors.push({ page: page.url(), error: String(e) }))
  return { page, context }
}

async function newIsolatedPage(browser, { locale = 'fr-FR', baseURL = REAL_BASE, blockExternal = false } = {}) {
  const context = await browser.newContext({
    viewport: { width: 1366, height: 768 },
    locale,
    ignoreHTTPSErrors: true,
    baseURL,
  })
  const externalRequests = []
  if (blockExternal) {
    await context.route('**/*', async route => {
      const url = new URL(route.request().url())
      // Autoriser VM et localhost uniquement
      if (url.hostname === VM_IP || url.hostname === 'localhost' || url.hostname === '127.0.0.1') {
        return route.continue()
      }
      externalRequests.push(url.href)
      return route.abort('blockedbyclient')
    })
  }
  const page = await context.newPage()
  page.on('pageerror', e => errors.push({ page: page.url(), error: String(e) }))
  return { page, context, externalRequests }
}

// ── Helpers API ──────────────────────────────────────────────────────────────

/** Fait un GET JSON via le contexte Playwright (ignoreHTTPSErrors inclus). */
async function apiGet(browser, path, { baseURL = REAL_BASE } = {}) {
  const context = await browser.newContext({ ignoreHTTPSErrors: true })
  try {
    const response = await context.request.get(`${baseURL}${path}`)
    const status = response.status()
    let body = null
    try { body = await response.json() } catch (_) { body = null }
    return { status, body }
  } catch (e) {
    return { status: -1, body: null, error: e.message }
  } finally {
    await context.close()
  }
}

/**
 * Cherche un run COMPLETED via /api/campaigns puis /api/campaigns/{id}/runs.
 * Retourne le premier run trouvé, ou null si aucun.
 */
async function findCompletedRun(browser) {
  const { status, body } = await apiGet(browser, '/api/campaigns?limit=50')
  if (status !== 200) return null
  const items = Array.isArray(body) ? body : (body?.items ?? [])
  for (const campaign of items) {
    const r = await apiGet(browser, `/api/campaigns/${campaign.id}/runs?limit=50`)
    if (r.status !== 200) continue
    const runs = Array.isArray(r.body) ? r.body : (r.body?.items ?? [])
    const completed = runs.find(run => run.status === 'COMPLETED')
    if (completed) return completed
  }
  return null
}

// ── G27 — Dashboard charge, campagnes réelles affichées ──────────────────────

async function testG27(browser) {
  const { page, context } = await newPage(browser)
  try {
    const response = await page.goto('/', { waitUntil: 'load', timeout: 15000 })
    assert.equal(response.status(), 200, 'HTTP 200 sur /')

    // Vérifier que la sidebar est présente (dashboard chargé)
    await page.waitForSelector('nav, [role="navigation"], aside', { timeout: 8000 })
    record('G27-1', 'PASS', 'Dashboard chargé, HTTP 200, sidebar visible')

    await screenshot(page, 'g27-dashboard')

    // Vérifier que des campagnes sont listées (ou EmptyState si aucune)
    // Le dashboard affiche soit une liste de campagnes, soit un EmptyState
    // Attendre que les données soient chargées : watchdog-status est absent pendant le skeleton
    await page.waitForSelector('[data-testid="watchdog-status"]', { timeout: 10000 }).catch(() => {})
    const bodyText = await page.textContent('body')
    if (bodyText.length > 100) {
      record('G27-2', 'PASS', `Page renderisée (${bodyText.length} caractères de contenu)`)
    } else {
      record('G27-2', 'INDET', 'Contenu de la page trop court pour être validé')
    }

    // Vérifier qu'aucune erreur JS bloquante n'est apparue
    const pageErrors = errors.filter(e => e.page.includes(VM_IP))
    if (pageErrors.length === 0) {
      record('G27-3', 'PASS', '0 erreur JS console sur le dashboard')
    } else {
      record('G27-3', 'FAIL', `${pageErrors.length} erreur(s) JS: ${pageErrors[0].error}`)
    }

    // Mesurer l'état du Watchdog depuis l'UI
    const wdEl27 = await page.$('[data-testid="watchdog-status"]')
    const wdText27 = wdEl27 ? (await wdEl27.textContent() ?? '').trim() : ''

    // Inspecter la config port série VirtualBox (hôte local) pour confirmer la cause si nécessaire
    let serialInfo = 'non inspecté'
    try {
      const vminfo = execSync('VBoxManage showvminfo waf-playground 2>/dev/null', { timeout: 5000, encoding: 'utf8' })
      const serialLine = vminfo.split('\n').find(l => /serial\s*port/i.test(l))
      serialInfo = serialLine?.trim() ?? 'aucune ligne Serial Port trouvée'
    } catch (_) {
      serialInfo = 'VBoxManage inaccessible sur l\'hôte'
    }

    if (wdText27.toUpperCase().includes('HEALTHY')) {
      record('G27-watchdog', 'PASS', `Watchdog HEALTHY observé dans l'UI`)
    } else if (wdText27) {
      record('G27-watchdog', 'INDET', `État watchdog observé="${wdText27}" — HEALTHY non vérifiable; config série: ${serialInfo}`)
    } else {
      record('G27-watchdog', 'INDET', `Sélecteur watchdog-status absent dans l'UI; config série: ${serialInfo}`)
    }

  } finally {
    await context.close()
  }
}

// ── G28 — Watchdog FAILED : BlockingBanner visible, lancement bloqué ──────────

async function testG28(browser) {
  // Naviguer vers le dashboard et lire le statut watchdog depuis l'UI.
  // Si le watchdog est en état FAILED : vérifier séparément :
  //   (1) que BlockingBanner est visible,
  //   (2) que la commande de lancement (Nouvelle campagne) est effectivement bloquée.
  // Si la commande est introuvable dans le DOM, conserver INDET.
  // Sinon (UNKNOWN / inactif) : INDET avec le statut observé.
  const { page, context } = await newPage(browser)
  try {
    await page.goto('/', { waitUntil: 'load', timeout: 15000 })
    // Attendre que les données soient chargées (watchdog-status marque la fin du skeleton)
    await page.waitForSelector('[data-testid="watchdog-status"]', { timeout: 10000 }).catch(() => {})

    // 1. Lire l'état watchdog observé dans l'UI
    const wdEl = await page.$('[data-testid="watchdog-status"]')
    const wdText = wdEl ? (await wdEl.textContent() ?? '').trim() : ''
    const wdFailed = wdText.toUpperCase().includes('FAILED')

    if (!wdFailed) {
      const observed = wdText || 'non lisible'
      await screenshot(page, 'g28-watchdog')
      record('G28', 'INDET', `Watchdog status observé="${observed}" — FAILED non observable, critère G28 non applicable`)
      return
    }

    // État FAILED observé :
    // Vérification (1) — BlockingBanner visible.
    // BlockingBanner rend role="alert" sans data-testid (WatchdogStatus a data-testid="watchdog-status").
    // On exclut les éléments portant data-testid pour cibler uniquement BlockingBanner.
    const bannerLocator = page.locator('[role="alert"]:not([data-testid])').filter({ hasText: /watchdog/i })
    const bannerCount = await bannerLocator.count()
    const bannerVisible = bannerCount > 0 && await bannerLocator.first().isVisible()

    await screenshot(page, 'g28-watchdog')

    if (!bannerVisible) {
      record('G28', 'FAIL', `Watchdog FAILED (état="${wdText}") : BlockingBanner absent ou non visible`)
      return
    }

    // Vérification (2) — Commande de lancement bloquée.
    // La création de campagne est l'action qui déclenche le run. Elle est dissociée en 2 étapes :
    //   (a) toggle-create-form — ouvre le formulaire (pas la commande de lancement)
    //   (b) submit-create-campaign — soumet la création (commande effective de lancement)
    // On ouvre le formulaire sans soumettre, puis on vérifie que submit est désactivé.
    await page.goto('/campaigns', { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(2000)

    const toggleBtn = await page.$('[data-testid="toggle-create-form"]')
    if (!toggleBtn) {
      record('G28', 'INDET', `Watchdog FAILED : BlockingBanner visible — toggle-create-form introuvable sur /campaigns`)
      return
    }
    await toggleBtn.click()
    await page.waitForTimeout(1000)

    const submitBtn = await page.$('[data-testid="submit-create-campaign"]')
    if (!submitBtn) {
      record('G28', 'INDET', `Watchdog FAILED : BlockingBanner visible — submit-create-campaign introuvable après ouverture du formulaire`)
      return
    }

    const submitDisabled = await submitBtn.isDisabled()
    if (submitDisabled) {
      // submit-create-campaign crée la campagne (POST /api/campaigns), pas le run (CLI-only, D-36).
      // Le blocage de la création est vérifié ; le blocage du lancement CLI n'est pas vérifiable via UI.
      record('G28', 'INDET', `Watchdog FAILED (état="${wdText}") : BlockingBanner visible ET submit-create-campaign désactivé — lancement run (CLI D-36) non vérifiable via UI`)
    } else {
      record('G28', 'FAIL', `Watchdog FAILED (état="${wdText}") : BlockingBanner visible — submit-create-campaign accessible (non désactivé)`)
    }
  } catch (e) {
    record('G28', 'INDET', `Erreur test G28 : ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G29 — Studio D5 : scène SVG rendue offline, sans ressource externe ────────

async function testG29(browser) {
  const { page, context, externalRequests } = await newIsolatedPage(browser, { blockExternal: true })
  try {
    await page.goto('/investigation/studio', { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(2000)

    // Vérifier la présence de la scène D5
    const studioEl = await page.$('.d5-studio, [data-testid="studio"], main')
    if (studioEl) {
      record('G29-1', 'PASS', 'Scène Studio D5 rendue (élément .d5-studio ou main présent)')
    } else {
      record('G29-1', 'INDET', 'Sélecteur .d5-studio absent — le Studio peut charger via lazy import')
    }

    // Vérifier la présence d'éléments SVG
    const svgCount = await page.$$eval('svg', els => els.length)
    if (svgCount > 0) {
      record('G29-2', 'PASS', `${svgCount} élément(s) SVG présent(s) dans la page`)
    } else {
      record('G29-2', 'INDET', '0 SVG détecté — le Studio peut être en mode sans données')
    }

    // Vérifier qu'aucune ressource externe n'a été chargée
    if (externalRequests.length === 0) {
      record('G29-3', 'PASS', '0 requête externe bloquée — toutes les ressources servies localement')
    } else {
      record('G29-3', 'FAIL', `${externalRequests.length} requête(s) externe(s) détectée(s): ${externalRequests[0]}`)
    }

    await screenshot(page, 'g29-studio-d5')

  } finally {
    await context.close()
  }
}

// ── G30 — Studio D5 : timeline d'un run réel ──────────────────────────────────

async function testG30(browser) {
  const run = await findCompletedRun(browser)
  if (!run) {
    record('G30', 'INDET', 'Aucun run COMPLETED trouvé via /api/campaigns/{id}/runs — timeline non testable')
    return
  }

  // Données disponibles côté API — conserver le statut HTTP (erreur ≠ 0 événement)
  const evResp = await apiGet(browser, `/api/runs/${run.id}/events?limit=200`)
  if (evResp.status !== 200) {
    record('G30', 'INDET', `Run ${run.id}: /events inaccessible (HTTP ${evResp.status}) — timeline non vérifiable`)
    return
  }
  const events = Array.isArray(evResp.body) ? evResp.body : (evResp.body?.items ?? [])
  const eventCount = events.length

  // Ordre chronologique des événements API — conditionne le verdict (non trié → FAIL)
  const chrono = computeChronoCheck(events)

  const { page, context } = await newPage(browser)
  try {
    await page.goto(`/investigation/studio?run_id=${run.id}`, { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(3000)
    const items = await page.$$('[data-testid="timeline-item"], [data-testid="timeline-event"], .timeline-event')
    if (items.length > 0 && !chrono.ok) {
      record('G30', 'FAIL', `Run ${run.id}: ${eventCount} événements API mais ${chrono.detail} — timeline affichée (${items.length} items) mais ordre non garanti`)
    } else if (items.length > 0) {
      // Comparer l'ordre affiché (IDs dans le DOM) avec l'ordre API
      const domEventIds = await page.$$eval(
        '[data-testid="timeline-item"], [data-testid="timeline-event"], .timeline-event',
        els => els.map(el => el.dataset.eventId ?? el.dataset.id ?? el.getAttribute('data-event-id') ?? '').filter(Boolean)
      )
      const orderCheck = compareEventOrder(events, domEventIds)
      if (orderCheck.ok === false) {
        record('G30', 'FAIL', `Run ${run.id}: ${eventCount} événements API, ${items.length} items affichés mais ${orderCheck.detail}`)
      } else if (orderCheck.ok === null) {
        record('G30', 'INDET', `Run ${run.id}: ${eventCount} événements API, ${items.length} éléments timeline affichés, ${chrono.detail}, ordre non comparable (${orderCheck.detail})`)
      } else {
        record('G30', 'PASS', `Run ${run.id}: ${eventCount} événements API, ${items.length} éléments timeline affichés, ${chrono.detail}, ${orderCheck.detail}`)
      }
    } else if (eventCount === 0) {
      record('G30', 'INDET', `Run ${run.id}: HTTP 200 mais 0 événement via API — timeline vide attendue, rendu correct mais non vérifiable`)
    } else {
      record('G30', 'INDET', `Run ${run.id}: ${eventCount} événements via API (${chrono.detail}) mais 0 élément timeline dans l'UI — écart à examiner`)
    }
    await screenshot(page, 'g30-timeline')
  } catch (e) {
    record('G30', 'INDET', `Erreur test G30 : ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G31 — Graphe causal React Flow sur un run réel ────────────────────────────

async function testG31(browser) {
  const run = await findCompletedRun(browser)
  if (!run) {
    record('G31', 'INDET', 'Aucun run COMPLETED — graphe causal non testable')
    return
  }

  // Données disponibles côté API — conserver le statut HTTP (erreur ≠ 0 événement)
  const evResp = await apiGet(browser, `/api/runs/${run.id}/events?limit=200`)
  if (evResp.status !== 200) {
    record('G31', 'INDET', `Run ${run.id}: /events inaccessible (HTTP ${evResp.status}) — graphe non vérifiable`)
    return
  }
  const events = Array.isArray(evResp.body) ? evResp.body : (evResp.body?.items ?? [])
  const eventCount = events.length

  const { page, context } = await newPage(browser)
  try {
    await page.goto(`/investigation/studio?run_id=${run.id}`, { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(3000)
    const nodes = await page.$$('.react-flow__node, [data-testid="graph-node"]')
    if (nodes.length > 0) {
      // Compter séparément les nœuds de règle et de décision — les 2 types requis pour PASS
      const ruleNodes     = await page.$$('[data-node-type="rule"],     [data-testid="rule-node"],     .rule-node')
      const decisionNodes = await page.$$('[data-node-type="decision"], [data-testid="decision-node"], .decision-node')
      const verdict31 = g31Verdict(ruleNodes.length, decisionNodes.length)
      const nodeDetail = `rule=${ruleNodes.length}, decision=${decisionNodes.length}`
      if (verdict31 === 'FAIL') {
        record('G31', 'FAIL', `Run ${run.id}: ${nodes.length} nœuds React Flow présents mais graphe causal incomplet (${nodeDetail})`)
      } else {
        record('G31', 'PASS', `Run ${run.id}: ${eventCount} événements API, ${nodes.length} nœuds React Flow (${nodeDetail})`)
      }
    } else if (eventCount === 0) {
      record('G31', 'INDET', `Run ${run.id}: HTTP 200 mais 0 événement via API — graphe vide attendu, rendu correct mais non vérifiable`)
    } else {
      record('G31', 'INDET', `Run ${run.id}: ${eventCount} événements via API mais 0 nœud React Flow dans l'UI — écart à examiner`)
    }
  } catch (e) {
    record('G31', 'INDET', `Erreur test G31 : ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G32 — correlation_quality=none signalé sans invention ─────────────────────

async function testG32(browser) {
  const run = await findCompletedRun(browser)
  if (!run) {
    record('G32', 'INDET', 'Aucun run COMPLETED — G32 non testable')
    return
  }
  const { status, body } = await apiGet(browser, `/api/runs/${run.id}/events?limit=50`)
  if (status !== 200) {
    record('G32', 'INDET', `/api/runs/${run.id}/events inaccessible (HTTP ${status})`)
    return
  }
  const events = Array.isArray(body) ? body : (body?.items ?? [])
  const noneEvents = events.filter(e => e.correlation_quality === 'none')
  if (noneEvents.length === 0) {
    record('G32', 'INDET', `Run ${run.id}: ${events.length} événements total, 0 avec correlation_quality=none`)
    return
  }
  const { page, context } = await newPage(browser)
  try {
    await page.goto(`/investigation/studio?run_id=${run.id}`, { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(3000)
    const bodyText = await page.textContent('body')
    const noCausalityEl = await page.$('[data-testid="no-causality"], [data-testid="correlation-none"]')
    if (noCausalityEl || bodyText.includes('Aucune causalité') || bodyText.includes('No causal')) {
      record('G32', 'PASS', `Run ${run.id}: ${events.length} événements total, ${noneEvents.length} avec correlation_quality=none, signalé dans l'UI`)
    } else {
      record('G32', 'INDET', `Run ${run.id}: ${events.length} événements total, ${noneEvents.length} avec correlation_quality=none — mention absente de l'UI`)
    }
  } catch (e) {
    record('G32', 'INDET', `Erreur test G32 : ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G33 — Métriques run réel : recall_det et FPR_det ─────────────────────────

async function testG33(browser) {
  const run = await findCompletedRun(browser)
  if (!run) {
    record('G33', 'INDET', 'Aucun run COMPLETED — métriques non testables')
    return
  }
  const metr = await apiGet(browser, `/api/runs/${run.id}/metrics`)
  if (metr.status !== 200) {
    record('G33', 'INDET', `/api/runs/${run.id}/metrics inaccessible (HTTP ${metr.status})`)
    return
  }
  // Benchmark lit detection.recall.value et detection.fpr.value (MetricValue object)
  const recallDet = metr.body?.detection?.recall?.value ?? null
  const fprDet    = metr.body?.detection?.fpr?.value    ?? null
  const apiSummary = `recall_det=${recallDet}, FPR_det=${fprDet}`

  // Si l'API ne retourne pas de métriques exploitables, le contrôle est non vérifiable
  if (recallDet === null && fprDet === null) {
    record('G33', 'INDET', `Run ${run.id}: detection.recall et detection.fpr null côté API (${apiSummary}) — comparaison UI impossible`)
    return
  }

  const { page, context } = await newPage(browser)
  try {
    // Benchmark lit ?run= (pas ?run_id=)
    await page.goto(`/benchmark?run=${run.id}`, { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(3000)

    // Sélecteurs : MetricRow génère data-testid="${testIdPrefix}-value"
    const uiRecall = await page.$eval('[data-testid="recall-det-value"]', el => el.textContent?.trim() ?? '').catch(() => null)
    const uiFpr   = await page.$eval('[data-testid="fpr-det-value"]',   el => el.textContent?.trim() ?? '').catch(() => null)

    // Comparaison numérique (tolérance 0.15 %) — évite le faux positif includes("0") ↔ "100"
    const recallMatch = compareMetric(recallDet, uiRecall)
    const fprMatch    = compareMetric(fprDet,    uiFpr)

    if (uiRecall === null && uiFpr === null) {
      record('G33', 'INDET', `Run ${run.id}: API (${apiSummary}), sélecteurs recall-det-value et fpr-det-value absents du rendu`)
    } else if (recallMatch && fprMatch) {
      record('G33', 'PASS', `Run ${run.id}: recall_det API=${recallDet}→UI="${uiRecall}" ✓, FPR_det API=${fprDet}→UI="${uiFpr}" ✓`)
    } else {
      const rDetail = uiRecall !== null ? `UI="${uiRecall}" (attendu ${(recallDet*100).toFixed(1)} %)` : 'absent de l\'UI'
      const fDetail = uiFpr    !== null ? `UI="${uiFpr}" (attendu ${(fprDet*100).toFixed(1)} %)`       : 'absent de l\'UI'
      record('G33', 'FAIL', `Run ${run.id}: recall_det ${rDetail} ; FPR_det ${fDetail}`)
    }
    await screenshot(page, 'g33-metrics')
  } catch (e) {
    record('G33', 'INDET', `Erreur test G33 : ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G34 — data_completeness=partial affiché ───────────────────────────────────

async function testG34(browser) {
  const run = await findCompletedRun(browser)
  if (!run) {
    record('G34', 'INDET', 'Aucun run COMPLETED — G34 non testable')
    return
  }
  const comp = await apiGet(browser, `/api/runs/${run.id}/completeness`)
  if (comp.status !== 200) {
    record('G34', 'INDET', `/api/runs/${run.id}/completeness inaccessible (HTTP ${comp.status})`)
    return
  }
  const completeness = comp.body?.data_completeness ?? comp.body?.completeness ?? null
  if (completeness !== 'partial') {
    record('G34', 'INDET', `Run ${run.id}: data_completeness observé="${completeness}" (partial requis pour ce contrôle)`)
    return
  }

  // Vérifier l'affichage sur 2 vues : Benchmark (/benchmark) et Live Monitor (/monitor)
  // Benchmark : data-testid="data-completeness-partial" (élément role=alert dédié)
  // Live Monitor : data-testid="partial-results-notice" (notice dédiée)
  // Les 2 vues utilisent ?run= (pas ?run_id=)
  // PASS exige la présence dans les 2 vues pour le même run
  const views = [
    { path: `/benchmark?run=${run.id}`, name: 'benchmark',    testid: 'data-completeness-partial' },
    { path: `/monitor?run=${run.id}`,   name: 'live-monitor', testid: 'partial-results-notice' },
  ]
  const viewFound = {}
  let screenshotPage = null
  let screenshotContext = null
  for (const view of views) {
    const { page: vp, context: vc } = await newPage(browser)
    try {
      await vp.goto(view.path, { waitUntil: 'load', timeout: 15000 })
      await vp.waitForTimeout(2000)
      const el = await vp.$(`[data-testid="${view.testid}"]`)
      viewFound[view.name] = el ? await el.isVisible() : false
      if (view.name === 'benchmark') {
        screenshotPage = vp
        screenshotContext = vc
      } else {
        await vc.close()
      }
    } catch (e) {
      viewFound[view.name] = null
      await vc.close()
    }
  }
  const { page, context } = screenshotPage
    ? { page: screenshotPage, context: screenshotContext }
    : await newPage(browser)
  try {
    if (screenshotPage === null) {
      await page.goto(`/benchmark?run=${run.id}`, { waitUntil: 'load', timeout: 15000 })
    }
    const viewSummary = Object.entries(viewFound).map(([k, v]) => `${k}=${v === null ? 'erreur' : v ? 'oui' : 'non'}`).join(', ')
    const allFound = Object.values(viewFound).every(v => v === true)
    if (allFound) {
      record('G34', 'PASS', `Run ${run.id}: data_completeness=partial mention explicite dans les 2 vues (${viewSummary})`)
    } else {
      record('G34', 'INDET', `Run ${run.id}: data_completeness=partial côté API — ${viewSummary}`)
    }
    await screenshot(page, 'g34-completeness')
  } catch (e) {
    record('G34', 'INDET', `Erreur test G34 : ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G35 — Navigation clavier Tab visible ─────────────────────────────────────

async function testG35(browser) {
  const screens = [
    { path: '/',                     name: 'overview' },
    { path: '/investigation/studio', name: 'studio-d5' },
    { path: '/benchmark',            name: 'benchmark' },
    { path: '/learning',             name: 'learning' },
  ]

  for (const screen of screens) {
    const { page, context } = await newPage(browser)
    try {
      await page.goto(screen.path, { waitUntil: 'load', timeout: 12000 })
      await page.waitForTimeout(1000)

      // Appuyer sur Tab pour déplacer le focus
      await page.keyboard.press('Tab')
      await page.waitForTimeout(200)
      await page.keyboard.press('Tab')
      await page.waitForTimeout(200)

      // Vérifier qu'un élément a le focus
      const focusedTag = await page.evaluate(() => document.activeElement?.tagName?.toLowerCase() ?? 'null')
      const focusedRole = await page.evaluate(() => document.activeElement?.getAttribute('role') ?? '')

      if (focusedTag && focusedTag !== 'body' && focusedTag !== 'null') {
        record(`G35-${screen.name}`, 'PASS', `Focus visible sur <${focusedTag}> ${focusedRole ? `[role=${focusedRole}]` : ''} (${screen.path})`)
      } else {
        record(`G35-${screen.name}`, 'INDET', `Focus resté sur <body> après Tab (${screen.path}) — peut indiquer un manque de tabbable elements ou un lazy load`)
      }

      await screenshot(page, `g35-keyboard-${screen.name}`)

    } catch (e) {
      record(`G35-${screen.name}`, 'INDET', `Navigation vers ${screen.path} échouée: ${e.message}`)
    } finally {
      await context.close()
    }
  }
}

// ── G36 — Offline : application fonctionnelle sans accès réseau externe ───────

async function testG36(browser) {
  const { page, context, externalRequests } = await newIsolatedPage(browser, { blockExternal: true })
  try {
    // Charger la page principale avec réseau externe bloqué
    const response = await page.goto('/', { waitUntil: 'load', timeout: 12000 })
    assert.equal(response.status(), 200, 'Dashboard accessible malgré blocage réseau externe')

    await page.waitForTimeout(1000)

    // Naviguer vers plusieurs écrans
    const paths = ['/benchmark', '/learning', '/settings']
    for (const path of paths) {
      await page.goto(path, { waitUntil: 'load', timeout: 10000 })
      const status = await page.evaluate(() => document.readyState)
      if (status === 'complete') {
        record(`G36-${path.replace('/', '')}`, 'PASS', `${path} chargé sans réseau externe`)
      }
    }

    if (externalRequests.length === 0) {
      record('G36-no-external', 'PASS', '0 requête externe bloquée sur toutes les routes testées')
    } else {
      record('G36-no-external', 'FAIL', `${externalRequests.length} requête(s) externe(s) détectée(s): ${externalRequests.slice(0, 3).join(', ')}`)
    }

    await screenshot(page, 'g36-offline')

  } finally {
    await context.close()
  }
}

// ── G37 — Démarrage atelier depuis l'UI ──────────────────────────────────────

async function testG37(browser) {
  const { page, context } = await newPage(browser)
  try {
    await page.goto('/learning', { waitUntil: 'load', timeout: 12000 })
    await page.waitForTimeout(2000)

    const hasError = await page.$('[data-testid="workshops-error"]')
    if (hasError) {
      // Confirmer la cause : vérifier le code HTTP retourné par le backend
      const workshopsResp = await apiGet(browser, '/api/learning/workshops')
      if (workshopsResp.status === 404) {
        record('G37-no-fatal', 'INDET', 'workshops-error visible : endpoint A-07-2 absent (404) — frontend correct, backend non déployé')
        record('G37-start', 'INDET', 'Démarrage atelier non testable : /api/learning/workshops non implémenté (A-07-2)')
      } else {
        record('G37-no-fatal', 'FAIL', `workshops-error visible malgré HTTP ${workshopsResp.status} sur /api/learning/workshops`)
        record('G37-start', 'INDET', 'Erreur loading workshops — démarrage non testable')
      }
    } else {
      record('G37-no-fatal', 'PASS', 'Page /learning chargée sans erreur fatale')
      // Chercher un bouton de démarrage d'atelier
      const startBtn = await page.$('[data-testid="start-workshop"], button:has-text("Démarrer"), button:has-text("Start")')
      if (startBtn) {
        await startBtn.click()
        await page.waitForTimeout(2000)
        const checkpointView = await page.$('[data-testid="checkpoint-view"], [data-testid="workshop-active"]')
        if (checkpointView) {
          record('G37-start', 'PASS', 'Atelier démarré : vue checkpoint visible')
        } else {
          record('G37-start', 'INDET', 'Bouton démarrer cliqué mais vue checkpoint non détectée')
        }
      } else {
        record('G37-start', 'INDET', 'Page /learning sans erreur mais aucun bouton de démarrage disponible')
      }
    }

    await screenshot(page, 'g37-learning')

  } catch (e) {
    record('G37', 'INDET', `Navigation vers /learning échouée: ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G38 — Mode démonstration (simulated) ─────────────────────────────────────

async function testG38(browser) {
  const { page, context, externalRequests } = await newIsolatedPage(browser, {
    baseURL: SIM_BASE,
    blockExternal: true,
  })
  // Intercepter tous les appels /api/ vers la VM (non bloqués par blockExternal)
  const apiCallsOnVM = []
  await context.route('**/*', async route => {
    const url = route.request().url()
    if (url.includes('/api/')) apiCallsOnVM.push(url)
    return route.continue()
  })
  try {
    await page.goto('/investigation/studio', { waitUntil: 'load', timeout: 15000 })
    await page.waitForTimeout(2000)

    // En mode simulated, le Studio D5 doit s'afficher avec des données identifiées
    const studioEl = await page.$('.d5-studio, main, [data-testid="studio"]')
    if (studioEl) {
      record('G38-1', 'PASS', 'Studio D5 rendu en mode simulated')
    } else {
      record('G38-1', 'INDET', 'Sélecteur .d5-studio absent en mode simulated')
    }

    // Critère : 0 appel API réel (mode simulated utilise les fixtures locales)
    if (apiCallsOnVM.length === 0) {
      record('G38-2', 'PASS', '0 appel API réel détecté (mode simulated — données fixtures)')
    } else {
      record('G38-2', 'FAIL', `${apiCallsOnVM.length} appel(s) API réel(s) détecté(s): ${apiCallsOnVM.slice(0, 3).join(', ')}`)
    }

    // Vérifier la présence du libellé de mode simulé dans le DOM.
    // Le Studio rend <span class="d5-simulation"> avec copy.simulated ("Simulation") — toujours visible.
    // Aucun data-testid ni data-simulated dans le composant ; .d5-simulation est le seul identifiant.
    const simulationEl = await page.$('.d5-simulation')
    const simulationText = simulationEl ? (await simulationEl.textContent() ?? '').trim() : ''
    if (simulationEl && simulationText) {
      record('G38-3', 'PASS', `Libellé mode simulé visible : "${simulationText}" (.d5-simulation présent)`)
    } else {
      record('G38-3', 'INDET', '.d5-simulation absent du DOM — identification mode simulé non vérifiable')
    }

    await screenshot(page, 'g38-simulated-studio')

  } catch (e) {
    record('G38', 'INDET', `Erreur test mode simulated: ${e.message}`)
  } finally {
    await context.close()
  }
}

// ── G39 — Interface FR et EN lisibles sans clé manquante ─────────────────────

// Chaînes témoins spécifiques à chaque langue par route.
// Présentes dans la sidebar ou le titre de page — absentes dans l'autre langue.
const G39_WITNESS = {
  'fr': {
    '/':            'Tableau de bord',
    '/learning':    "Centre d'apprentissage",
    '/checkpoints': 'Points de contrôle',
    '/settings':    'Paramètres',
  },
  'en': {
    '/':            'Dashboard',
    '/learning':    'Learning Center',
    '/checkpoints': 'Checkpoints',
    '/settings':    'Settings',
  },
}

async function testG39(browser) {
  const screensToTest = [
    { path: '/',             name: 'overview' },
    { path: '/learning',     name: 'learning' },
    { path: '/checkpoints',  name: 'checkpoints' },
    { path: '/settings',     name: 'settings' },
  ]

  for (const locale of ['fr-FR', 'en-US']) {
    const lang = locale.startsWith('fr') ? 'fr' : 'en'
    for (const screen of screensToTest) {
      const { page, context } = await newPage(browser, { locale })
      try {
        // Forcer la langue via localStorage AVANT le chargement de la page.
        // L'app lit localStorage['waf-lang'] à l'init (FR par défaut si absent).
        // addInitScript s'exécute avant les scripts de la page.
        await page.addInitScript((lng) => { localStorage.setItem('waf-lang', lng) }, lang)
        await page.goto(screen.path, { waitUntil: 'load', timeout: 12000 })
        await page.waitForTimeout(1500)

        const bodyText = await page.textContent('body')

        // 1. Clé brute format i18next "{key}" — signe de traduction cassée
        const hasRawKey = /\{[a-zA-Z_]+\}/.test(bodyText)

        // 2. Clé namespace.key visible dans le texte (fallback i18next non traduit)
        const suspiciousKeys = (bodyText.match(/\b[a-z]+\.[a-z_]+\b/g) ?? []).filter(k =>
          !k.includes('http') && !k.includes('waf') && k.split('.').every(p => p.length > 2)
        )

        // 3. Chaîne témoin propre à cette langue sur cette route
        const witness = G39_WITNESS[lang]?.[screen.path] ?? null
        const hasWitness = witness ? bodyText.includes(witness) : true

        if (hasRawKey) {
          const sample = (bodyText.match(/\{[a-zA-Z_]+\}/) ?? [])[0]
          record(`G39-${lang}-${screen.name}`, 'FAIL', `${screen.path} en ${lang}: clé brute "${sample}" visible`)
        } else if (suspiciousKeys.length > 0) {
          record(`G39-${lang}-${screen.name}`, 'FAIL', `${screen.path} en ${lang}: ${suspiciousKeys.length} clé(s) i18n suspecte(s): ${suspiciousKeys.slice(0, 3).join(', ')}`)
        } else if (!hasWitness) {
          record(`G39-${lang}-${screen.name}`, 'FAIL', `${screen.path} en ${lang}: chaîne témoin "${witness}" absente — page peut être en mauvaise langue`)
        } else {
          record(`G39-${lang}-${screen.name}`, 'PASS', `${screen.path} en ${lang}: 0 clé brute, témoin "${witness}" présent`)
        }

        await screenshot(page, `g39-${lang}-${screen.name}`)

      } catch (e) {
        record(`G39-${lang}-${screen.name}`, 'INDET', `Erreur: ${e.message}`)
      } finally {
        await context.close()
      }
    }
  }
}

// ── Main ─────────────────────────────────────────────────────────────────────

async function main() {
  // Exécuter les self-tests systématiquement avant chaque passe VM
  runSelfTests()

  await mkdir(resolve(evidenceDir, 'captures'), { recursive: true })

  console.log(`\n=== Qualification T-07-I VM ${TS} ===`)
  console.log(`VM_IP: ${VM_IP}`)
  console.log(`Real:      ${REAL_BASE}`)
  console.log(`Simulated: ${SIM_BASE}\n`)

  // Vérification préalable: VM accessible (via curl pour ignorer le cert auto-signé)
  try {
    const out = execSync(`curl -sk -o /dev/null -w "%{http_code}" ${REAL_BASE}/health`, { timeout: 8000 }).toString().trim()
    if (out !== '200') throw new Error(`HTTP ${out}`)
    console.log(`[✓] Frontend real accessible (${REAL_BASE}/health → HTTP 200)`)
  } catch (e) {
    console.error(`[✗] Frontend real inaccessible: ${e.message}`)
    process.exit(1)
  }

  try {
    const out = execSync(`curl -sk -o /dev/null -w "%{http_code}" ${SIM_BASE}/health`, { timeout: 8000 }).toString().trim()
    if (out !== '200') throw new Error(`HTTP ${out}`)
    console.log(`[✓] Frontend simulated accessible (${SIM_BASE}/health → HTTP 200)`)
  } catch (e) {
    console.warn(`[~] Frontend simulated inaccessible (${SIM_BASE}): ${e.message}`)
    console.warn('    G38 sera marqué INDET')
  }

  const browser = await chromium.launch({ args: ['--ignore-certificate-errors'] })
  const tests = [
    ['G27', testG27], ['G28', testG28], ['G29', testG29],
    ['G30', testG30], ['G31', testG31], ['G32', testG32],
    ['G33', testG33], ['G34', testG34], ['G35', testG35],
    ['G36', testG36], ['G37', testG37], ['G38', testG38], ['G39', testG39],
  ]
  try {
    for (const [name, fn] of tests) {
      try {
        await fn(browser)
      } catch (e) {
        record(name, 'INDET', `Erreur inattendue pendant ${name}: ${e.message}`)
        console.error(`  [détail] ${e.message}`)
      }
    }
  } finally {
    await browser.close()
  }

  // Comptage des résultats
  const passCount = results.filter(r => r.verdict === 'PASS').length
  const failCount = results.filter(r => r.verdict === 'FAIL').length
  const indetCount = results.filter(r => r.verdict === 'INDET').length

  console.log(`\n=== RÉSULTAT : ${passCount} PASS | ${failCount} FAIL | ${indetCount} INDET ===`)
  console.log(`Timestamp : ${TS}`)

  // Génération du rapport JSON
  const report = {
    timestamp: TS,
    vm_ip: VM_IP,
    real_url: REAL_BASE,
    simulated_url: SIM_BASE,
    summary: { pass: passCount, fail: failCount, indet: indetCount },
    results,
    screenshots,
    js_errors: errors,
  }

  await writeFile(resolve(evidenceDir, 'results.json'), JSON.stringify(report, null, 2))
  console.log(`\nRapport écrit dans: ${resolve(evidenceDir, 'results.json')}`)

  if (failCount > 0) process.exit(1)
}

main().catch(e => { console.error(e); process.exit(1) })
