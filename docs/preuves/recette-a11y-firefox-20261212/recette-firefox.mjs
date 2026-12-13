/**
 * Recette accessibilité manuelle — Firefox (Playwright)
 * LOT-01 · Studio D5 · 12 décembre 2026
 *
 * Périmètre : violations et items de vérification manuelle axe-core dans Firefox,
 * navigation clavier, focus, ordre de tabulation, zoom 200 %, langue.
 * Ne modifie pas le rendu. Ne lance pas de bascule.
 */

import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import { resolve, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import pkg from '/home/merlin/Bureau/Merlin/demo/WAF-Playground/src/frontend/node_modules/playwright/index.js'
const { firefox } = pkg

const dir = dirname(fileURLToPath(import.meta.url))
const axePath = '/home/merlin/.cache/waf-d5-audit.TRb9bd/axe/package/axe.min.js'
const origin = 'http://127.0.0.1:41739'
const studio = origin + '/investigation/studio'
const states = ['blocked', 'detected', 'allowed', 'unknown']
const views = ['Graphe causal', 'Chronologie', 'Preuves']

const result = {
  date: '2026-12-12',
  browser: '',
  checks: [],
  violations: [],
  incomplete: [],
  keyboard: [],
  errors: [],
  warnings: [],
  outbound: [],
}

function pass(label) { result.checks.push({ label, status: 'PASS' }) }
function fail(label, detail) { result.checks.push({ label, status: 'FAIL', detail }) }

async function newPage(browser, label, viewport, locale = 'fr-FR') {
  const context = await browser.newContext({
    viewport, locale,
    serviceWorkers: 'block',
    reducedMotion: 'reduce',
  })
  await context.route('**/*', route => {
    const url = new URL(route.request().url())
    if (url.origin === origin) return route.continue()
    result.outbound.push({ label, url: url.href })
    return route.abort('blockedbyclient')
  })
  const page = await context.newPage()
  page.on('pageerror', e => result.errors.push({ label, error: String(e) }))
  page.on('console', m => {
    if (m.type() === 'error') result.errors.push({ label, error: m.text() })
    if (m.type() === 'warning') result.warnings.push({ label, warning: m.text() })
  })
  page.setDefaultTimeout(8000)
  return { page, context }
}

async function runAxe(page, label) {
  await page.addScriptTag({ path: axePath })
  const scan = await page.evaluate(async () => {
    const r = await window.axe.run({ runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })
    return {
      violations: r.violations.map(v => ({
        id: v.id, impact: v.impact,
        nodes: v.nodes.map(n => ({ target: n.target, summary: n.failureSummary }))
      })),
      incomplete: r.incomplete.map(i => ({ id: i.id, count: i.nodes.length }))
    }
  })
  if (scan.violations.length) result.violations.push({ label, items: scan.violations })
  result.incomplete.push({ label, items: scan.incomplete })
  return scan
}

async function choose(page, state) {
  await page.locator('.d5-scenarios [data-scenario=' + state + ']').click()
  await page.locator('.d5-studio[data-verdict=' + state + ']').waitFor()
}

async function screenshot(page, name) {
  await page.screenshot({ path: resolve(dir, 'captures', name + '.jpg'), type: 'jpeg', quality: 92 })
}

let browser
try {
  browser = await firefox.launch({ headless: true })
  result.browser = 'Firefox ' + browser.version()

  // ── 1. axe-core dans Firefox : quatre états + trois vues ──────────────────
  {
    const { page, context } = await newPage(browser, 'axe', { width: 1366, height: 768 })
    await page.goto(studio)
    await page.locator('.d5-studio').waitFor()
    for (const state of states) {
      await choose(page, state)
      await runAxe(page, 'axe·' + state)
    }
    for (const view of views) {
      await page.getByRole('navigation').getByRole('button', { name: view, exact: true }).click()
      await runAxe(page, 'axe·' + view)
    }
    const totalViolations = result.violations.reduce((n, v) => n + v.items.length, 0)
    if (totalViolations === 0) pass('Firefox axe WCAG AA — 0 violation')
    else fail('Firefox axe WCAG AA', totalViolations + ' violation(s)')
    await context.close()
  }

  // ── 2. Navigation clavier — ordre de tabulation ───────────────────────────
  {
    const { page, context } = await newPage(browser, 'keyboard', { width: 1366, height: 768 })
    await page.goto(studio)
    await page.locator('.d5-studio').waitFor()

    // Skip link doit être le premier tabbable et mener à #d5-main
    await page.keyboard.press('Tab')
    const skipText = await page.evaluate(() => document.activeElement?.textContent?.trim())
    assert.match(skipText ?? '', /aller à|skip/i)
    pass('skip link premier tabbable')

    // Entrée sur le skip link doit placer le focus sur #d5-main
    await page.keyboard.press('Enter')
    const afterSkip = await page.evaluate(() => document.activeElement?.id)
    assert.equal(afterSkip, 'd5-main')
    pass('skip link mène à #d5-main')

    // Rejeu : flèche dans le footer se déplace d'une étape
    await page.getByRole('button', { name: 'Redémarrer', exact: true }).focus()
    await page.getByRole('button', { name: 'Redémarrer', exact: true }).click()
    const footer = page.getByRole('contentinfo')
    await footer.getByRole('button', { name: 'Étape suivante', exact: true }).focus()
    await page.keyboard.press('ArrowRight')
    const marker = await page.locator('.d5-replay-markers button[aria-current=step]').getAttribute('aria-label')
    assert.match(marker ?? '', /^2\./)
    pass('touche ArrowRight avance d\u2019une \u00e9tape depuis le pied de page')

    // Home revient \u00e0 l'\u00e9tape 1
    await page.keyboard.press('Home')
    const first = await page.locator('.d5-replay-markers button[aria-current=step]').getAttribute('aria-label')
    assert.match(first ?? '', /^1\./)
    pass('touche Home revient \u00e0 l\u2019\u00e9tape 1')

    // End va à la dernière étape
    await page.keyboard.press('End')
    const last = await page.locator('.d5-replay-markers button[aria-current=step]').getAttribute('aria-label')
    const count = await page.locator('.d5-replay-markers button').count()
    assert.match(last ?? '', new RegExp('^' + count + '\\.'))
    pass('touche End va à la dernière étape')

    // Équipement sélectionnable au clavier
    await page.getByRole('navigation').getByRole('button', { name: 'Investigation', exact: true }).click()
    const waf = page.locator('button.d5-equipment.waf')
    await waf.focus()
    await page.keyboard.press('Enter')
    const inspectorTab = await page.getByRole('complementary').getByRole('button', { name: 'WAF', exact: true }).getAttribute('aria-pressed')
    assert.equal(inspectorTab, 'true')
    pass('Entr\u00e9e sur \u00e9quipement WAF active l\u2019onglet WAF de l\u2019inspecteur')

    await screenshot(page, '1366x768-clavier-firefox')
    await context.close()
  }

  // ── 3. Zoom 200 % (reflow CSS) ────────────────────────────────────────────
  {
    // Playwright n'expose pas deviceScaleFactor comme zoom navigateur réel,
    // mais on peut vérifier le reflow CSS à viewport étroit (simulant le zoom 200 %)
    const { page, context } = await newPage(browser, 'zoom', { width: 640, height: 400 })
    await page.goto(studio)
    await page.locator('.d5-studio').waitFor()
    const scroll = await page.evaluate(() => document.documentElement.scrollWidth)
    // Pas de débordement horizontal à viewport 640 px
    if (scroll <= 640) pass('reflow à 640 px (équivalent zoom 200 %) — pas de débordement horizontal')
    else fail('reflow à 640 px', 'scrollWidth=' + scroll + ' > 640')
    await screenshot(page, '640x400-zoom200')
    await context.close()
  }

  // ── 4. Langue EN dans Firefox ─────────────────────────────────────────────
  {
    const { page, context } = await newPage(browser, 'lang-en', { width: 1366, height: 768 }, 'en-US')
    await page.goto(studio)
    await page.locator('.d5-studio').waitFor()
    // L'interface démarre en FR (locale React, pas navigateur)
    const langAttr = await page.locator('.d5-studio').getAttribute('lang')
    assert.equal(langAttr, 'fr')
    // On bascule en EN via le sélecteur
    await page.getByRole('combobox', { name: 'Langue' }).selectOption('en')
    const langAttrEn = await page.locator('.d5-studio').getAttribute('lang')
    assert.equal(langAttrEn, 'en')
    // Le titre de région d'inspection est en anglais
    const regionName = await page.getByRole('complementary').getAttribute('aria-label')
    assert.match(regionName ?? '', /inspector/i)
    pass('passage FR→EN dans Firefox : lang et région inspection cohérents')
    await context.close()
  }

  // ── 5. aria-prohibited-attr dans Graphe causal (signalé comme incomplet) ──
  // Vérifie si la violation se matérialise en Firefox ou reste dans incomplete
  {
    const { page, context } = await newPage(browser, 'causal-aria', { width: 1366, height: 768 })
    await page.goto(studio)
    await page.locator('.d5-studio').waitFor()
    await page.getByRole('navigation').getByRole('button', { name: 'Graphe causal', exact: true }).click()
    await page.locator('.react-flow__edge').first().waitFor()
    const scan = await runAxe(page, 'aria-causal-firefox')
    const ariaViolation = scan.violations.find(v => v.id === 'aria-prohibited-attr')
    if (ariaViolation) {
      fail('aria-prohibited-attr Graphe causal Firefox', JSON.stringify(ariaViolation.nodes.map(n => n.target)))
    } else {
      const ariaIncomplete = scan.incomplete.find(i => i.id === 'aria-prohibited-attr')
      pass('aria-prohibited-attr Graphe causal Firefox : ' + (ariaIncomplete ? 'incomplet (' + ariaIncomplete.count + ' nœud(s))' : 'absent'))
    }
    await context.close()
  }

  // Synthèse
  if (result.errors.length) fail('0 erreur JS/console', result.errors.length + ' erreur(s)')
  else pass('0 erreur JS/console Firefox')
  if (result.outbound.length) fail('0 requête sortante', result.outbound.length + ' requête(s)')
  else pass('0 requête sortante Firefox')

} catch (e) {
  result.failure = e.stack
  process.exitCode = 1
} finally {
  if (browser) await browser.close()
  await writeFile(resolve(dir, 'firefox.json'), JSON.stringify(result, null, 2) + '\n')
  if (result.failure) {
    console.error(result.failure)
  } else {
    const failed = result.checks.filter(c => c.status === 'FAIL')
    console.log(result.checks.length + ' vérifications · ' + failed.length + ' échec(s)')
    for (const c of result.checks) console.log((c.status === 'PASS' ? 'PASS' : 'FAIL') + ' ' + c.label + (c.detail ? ' : ' + c.detail : ''))
    console.log('\nItems axe « vérification manuelle » par état :')
    for (const inc of result.incomplete) {
      if (inc.label.startsWith('axe·') || inc.label === 'aria-causal-firefox')
        console.log(' ' + inc.label + ' : ' + inc.items.map(i => i.id + '(' + i.count + ')').join(', '))
    }
    if (result.violations.length) {
      console.log('\nViolations Firefox :')
      for (const v of result.violations)
        for (const item of v.items)
          console.log(' [' + v.label + '] ' + item.id + ' (' + item.impact + ')')
    }
  }
}
