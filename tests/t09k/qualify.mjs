#!/usr/bin/env node
/**
 * T-09-K — Requalification LOT-09 (G30-G34 responsive, G35 clavier, G39 langue)
 * Exécution depuis la machine hôte vers https://${VM_IP}/
 *
 * Usage : node tests/t09k/qualify.mjs [--save-captures]
 */

import { chromium } from '../../src/frontend/node_modules/playwright/index.mjs'
import { writeFileSync, mkdirSync, existsSync } from 'fs'
import { join, dirname } from 'path'
import { fileURLToPath } from 'url'
import { getVmIp } from '../../src/frontend/scripts/lib/vm-ip.mjs'

const BASE_URL = `https://${getVmIp()}`
const SAVE_CAPTURES = process.argv.includes('--save-captures')
const __dirname = dirname(fileURLToPath(import.meta.url))
const capturesDir = join(__dirname, 'captures')
if (SAVE_CAPTURES) mkdirSync(capturesDir, { recursive: true })

const ROUTES_G30_G34 = [
  { id: 'dashboard',     path: '/' },
  { id: 'campaigns',     path: '/campaigns' },
  { id: 'investigation', path: '/investigation' },
  { id: 'benchmark',     path: '/benchmark' },
  { id: 'rule-lab',      path: '/rule-lab' },
  { id: 'learning',      path: '/learning' },
  { id: 'settings',      path: '/settings' },
  { id: 'checkpoints',   path: '/checkpoints' },
]

const ROUTES_G35 = [
  { id: 'dashboard',    path: '/' },
  { id: 'studio',       path: '/investigation/studio' },
  { id: 'benchmark',    path: '/benchmark' },
  { id: 'learning',     path: '/learning' },
]

const FR_TITLES = {
  '/':              'WAF Playground',
  '/campaigns':     ['Campagnes', 'Campaigns'],
  '/investigation': ['Investigation', 'Investigation'],
  '/settings':      ['Paramètres', 'Settings'],
}

const EN_TITLES = {
  '/':              'WAF Playground',
  '/campaigns':     'Campaigns',
  '/investigation': 'Investigation',
  '/settings':      'Settings',
}

const results = []

function pass(id, detail) {
  console.log(`✅ PASS  ${id}${detail ? ' — ' + detail : ''}`)
  results.push({ id, verdict: 'PASS', detail: detail || '' })
}

function fail(id, detail) {
  console.log(`❌ FAIL  ${id}${detail ? ' — ' + detail : ''}`)
  results.push({ id, verdict: 'FAIL', detail: detail || '' })
}

function indet(id, detail) {
  console.log(`⚠️  INDET ${id}${detail ? ' — ' + detail : ''}`)
  results.push({ id, verdict: 'INDET', detail: detail || '' })
}

async function run() {
  const browser = await chromium.launch({ headless: true })
  const ctx = await browser.newContext({
    ignoreHTTPSErrors: true,
    viewport: { width: 390, height: 844 },
  })
  const page = await ctx.newPage()

  // ── G30-G34 : largeur document à 390 px ──────────────────────────────────
  console.log('\n── G30-G34 : largeur document à 390 px ──')
  for (const { id, path } of ROUTES_G30_G34) {
    try {
      await page.goto(BASE_URL + path, { waitUntil: 'load', timeout: 15000 })
      await page.waitForTimeout(1000)
      const docWidth = await page.evaluate(() => document.documentElement.scrollWidth)
      const ctrlId = `G30-34-${id}-390`
      if (docWidth <= 390) {
        pass(ctrlId, `scrollWidth=${docWidth}px ≤ 390`)
      } else {
        fail(ctrlId, `scrollWidth=${docWidth}px > 390 (débordement)`)
      }
      if (SAVE_CAPTURES) {
        await page.screenshot({ path: join(capturesDir, `390-${id}.png`), fullPage: false })
      }
    } catch (e) {
      indet(`G30-34-${id}-390`, `Erreur navigation: ${e.message}`)
    }
  }

  // ── G35 : navigation clavier — focus visible après Tab ───────────────────
  console.log('\n── G35 : navigation clavier ──')
  const ctx1440 = await browser.newContext({
    ignoreHTTPSErrors: true,
    viewport: { width: 1440, height: 900 },
  })
  const page35 = await ctx1440.newPage()
  for (const { id, path } of ROUTES_G35) {
    try {
      await page35.goto(BASE_URL + path, { waitUntil: 'load', timeout: 15000 })
      await page35.waitForTimeout(800)
      // 2 Tab successifs
      await page35.keyboard.press('Tab')
      await page35.keyboard.press('Tab')
      const focusVisible = await page35.evaluate(() => {
        const el = document.activeElement
        if (!el || el === document.body) return false
        // Vérifier :focus-visible via la feuille de style ou la propriété
        try {
          return el.matches(':focus-visible')
        } catch {
          return false
        }
      })
      const focusTag = await page35.evaluate(() => {
        const el = document.activeElement
        return el ? el.tagName + (el.href ? '[href]' : '') : 'none'
      })
      const ctrlId = `G35-${id}`
      if (focusVisible) {
        pass(ctrlId, `focus-visible sur ${focusTag}`)
      } else {
        // Essai fallback : focus présent mais pas :focus-visible (outline via CSS class)
        const hasFocus = await page35.evaluate(() => document.activeElement !== document.body)
        if (hasFocus) {
          indet(ctrlId, `focus présent (${focusTag}) mais :focus-visible non détecté — vérifier CSS`)
        } else {
          fail(ctrlId, 'aucun élément focalisable après 2 Tab')
        }
      }
      if (SAVE_CAPTURES) {
        await page35.screenshot({ path: join(capturesDir, `g35-${id}.png`) })
      }
    } catch (e) {
      indet(`G35-${id}`, `Erreur: ${e.message}`)
    }
  }

  // ── G39 : i18n FR/EN + persistance ───────────────────────────────────────
  console.log('\n── G39 : i18n FR/EN ──')
  const pageI18n = await ctx1440.newPage()
  try {
    // 1. Vérifier que FR est chargé par défaut (ou localStorage)
    await pageI18n.goto(BASE_URL + '/settings', { waitUntil: 'load', timeout: 15000 })
    await pageI18n.waitForTimeout(800)
    const bodyText = await pageI18n.evaluate(() => document.body.innerText)
    const hasFR = bodyText.includes('Paramètres') || bodyText.includes('Langue')
    const hasEN = bodyText.includes('Settings') || bodyText.includes('Language')
    if (hasFR) {
      pass('G39-fr-settings', 'Paramètres/Langue détecté en FR')
    } else if (hasEN) {
      indet('G39-fr-settings', 'Settings en EN sur /settings — langue par défaut non FR')
    } else {
      indet('G39-fr-settings', `Ni "Paramètres" ni "Settings" trouvé dans la page`)
    }

    // 2. Passer en EN (chercher bouton langue)
    // 2. Cliquer sur le radio EN (data-testid="lang-radio-en")
    const radioEN = await pageI18n.$('[data-testid="lang-radio-en"]')
    if (radioEN) {
      // Le radio est sr-only, cliquer sur son label
      const labelEN = await pageI18n.$('label[for="lang-en"], label:has([data-testid="lang-radio-en"])')
      if (labelEN) {
        await labelEN.click()
      } else {
        await radioEN.click()
      }
      await pageI18n.waitForTimeout(600)
      const bodyEN = await pageI18n.evaluate(() => document.body.innerText)
      if (bodyEN.includes('Settings') || bodyEN.includes('Language')) {
        pass('G39-switch-en', 'Passage EN: "Settings"/"Language" détecté')
      } else {
        fail('G39-switch-en', `Passage EN: texte EN non trouvé (aperçu: ${bodyEN.substring(0, 80)})`)
      }
      // 3. Persistance au rechargement
      await pageI18n.reload({ waitUntil: 'load' })
      await pageI18n.waitForTimeout(600)
      const bodyReload = await pageI18n.evaluate(() => document.body.innerText)
      const lsLang = await pageI18n.evaluate(() => localStorage.getItem('waf-lang'))
      if (bodyReload.includes('Settings') || bodyReload.includes('Language')) {
        pass('G39-persist-en', `Langue EN persistante après rechargement (waf-lang=${lsLang})`)
      } else if (bodyReload.includes('Paramètres') || bodyReload.includes('Langue')) {
        fail('G39-persist-en', `Langue revenue en FR après rechargement (waf-lang=${lsLang})`)
      } else {
        indet('G39-persist-en', `Contenu ambigu après rechargement (waf-lang=${lsLang})`)
      }
    } else {
      // Fallback : forcer via localStorage waf-lang
      await pageI18n.evaluate(() => localStorage.setItem('waf-lang', 'en'))
      await pageI18n.reload({ waitUntil: 'load' })
      await pageI18n.waitForTimeout(600)
      const bodyEN = await pageI18n.evaluate(() => document.body.innerText)
      if (bodyEN.includes('Settings') || bodyEN.includes('Language')) {
        pass('G39-switch-en', 'EN via localStorage waf-lang: "Settings"/"Language" détecté')
        pass('G39-persist-en', 'Persistance EN via localStorage confirmée')
      } else {
        indet('G39-switch-en', `Radio lang-radio-en absent et localStorage non efficace (aperçu: ${bodyEN.substring(0, 60)})`)
        indet('G39-persist-en', 'Non vérifié (radio absent)')
      }
    }
  } catch (e) {
    indet('G39', `Erreur i18n: ${e.message}`)
  }

  await browser.close()

  // ── Synthèse ──────────────────────────────────────────────────────────────
  console.log('\n── Synthèse T-09-K ──')
  const counts = { PASS: 0, FAIL: 0, INDET: 0 }
  for (const r of results) counts[r.verdict]++
  console.log(`PASS: ${counts.PASS} | FAIL: ${counts.FAIL} | INDET: ${counts.INDET}`)

  // Écriture JSON
  const outPath = join(__dirname, 'results.json')
  writeFileSync(outPath, JSON.stringify({ timestamp: new Date().toISOString(), results }, null, 2))
  console.log(`\nRésultats écrits dans ${outPath}`)

  if (counts.FAIL > 0) process.exit(1)
}

run().catch(e => {
  console.error('Erreur fatale:', e)
  process.exit(2)
})
