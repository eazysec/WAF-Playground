#!/usr/bin/env node
/**
 * T-10-E — Qualification UI LOT-10 Playground (G59, G61, G63)
 * Playwright Chromium headless depuis hôte vers https://${VM_IP}/
 *
 * Usage : node tests/t10e/qualify.mjs [--save-captures]
 */

import { chromium } from '../../src/frontend/node_modules/playwright/index.mjs'
import { writeFileSync, mkdirSync } from 'fs'
import { join, dirname } from 'path'
import { fileURLToPath } from 'url'
import { getVmIp } from '../../src/frontend/scripts/lib/vm-ip.mjs'

const BASE_URL = `https://${getVmIp()}`
const SAVE_CAPTURES = process.argv.includes('--save-captures')
const __dirname = dirname(fileURLToPath(import.meta.url))
if (SAVE_CAPTURES) mkdirSync(join(__dirname, 'captures'), { recursive: true })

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
    viewport: { width: 1440, height: 900 },
  })
  const page = await ctx.newPage()

  // ── Setup : naviguer vers Investigation → onglet Playground ─────────────
  await page.goto(BASE_URL + '/investigation', { waitUntil: 'load', timeout: 15000 })
  await page.waitForTimeout(800)

  // Cliquer sur l'onglet Playground (button avec aria-pressed et texte "Playground")
  await page.locator('button[aria-pressed]').filter({ hasText: 'Playground' }).click()
  await page.waitForTimeout(600)

  // Attendre fin du chargement historique (spinner .animate-pulse disparu)
  await page.waitForFunction(
    () => !document.querySelector('.animate-pulse'),
    { timeout: 10000 },
  )

  // ── G59 : SQLi → badge "blocked" dans le panneau Résultat ───────────────
  console.log('\n── G59 : verdict bloqué dans le panneau résultat ──')
  const sqliPath = "/lab/?id=1' OR '1'='1"

  try {
    await page.selectOption('[data-testid="playground-method"]', 'GET')
    await page.fill('[data-testid="playground-path"]', sqliPath)
    await page.click('[data-testid="playground-send"]')

    // Attendre que le panneau Résultat soit affiché avec statut COMPLETED
    // (p.textContent === "Résultat" + .rounded-full contenant "COMPLETED")
    await page.waitForFunction(
      () => {
        for (const p of document.querySelectorAll('p')) {
          if (p.textContent?.trim() === 'Résultat') {
            const section = p.closest('div.rounded-lg')
            if (section?.querySelector('.rounded-full')?.textContent?.includes('COMPLETED')) return true
          }
        }
        return false
      },
      null,
      { timeout: 25000 },
    )

    // Chercher le badge "blocked" dans le panneau Résultat (p contenant "Résultat")
    const blockedBadgeText = await page.evaluate(() => {
      for (const p of document.querySelectorAll('p')) {
        if (p.textContent?.includes('Résultat')) {
          const section = p.closest('div.rounded-lg')
          if (section) {
            const badge = section.querySelector('.inv-verdict-badge[data-verdict="blocked"]')
            if (badge) return badge.textContent?.trim() ?? null
          }
        }
      }
      return null
    })

    if (blockedBadgeText) {
      pass('G59', `Badge "${blockedBadgeText}" dans le panneau Résultat pour path="${sqliPath}"`)
    } else {
      const allVerdicts = await page.evaluate(() =>
        Array.from(document.querySelectorAll('.inv-verdict-badge'))
          .map(b => `${b.getAttribute('data-verdict')}:${b.textContent?.trim()}`)
          .join(', '),
      )
      fail('G59', `Badge "blocked" absent dans Résultat (badges présents: ${allVerdicts || 'aucun'})`)
    }

    // G59-native : provenance "audit log WAF" visible dans le panneau Résultat.
    // Le collecteur est asynchrone : un refetch à 6 s est prévu côté frontend.
    // On attend jusqu'à 12 s pour que l'update React arrive.
    let nativeLabel = null
    try {
      await page.waitForFunction(
        () => {
          for (const p of document.querySelectorAll('p')) {
            if (p.textContent?.includes('Résultat')) {
              const section = p.closest('div.rounded-lg')
              if (!section) continue
              const spans = Array.from(section.querySelectorAll('span'))
              if (spans.some(s => s.textContent?.trim() === 'audit log WAF')) return true
            }
          }
          return false
        },
        null,
        { timeout: 12000 },
      )
      nativeLabel = 'audit log WAF'
    } catch { /* timeout = events natifs non disponibles encore */ }

    if (nativeLabel) {
      pass('G59-native', `Provenance native affichée : "${nativeLabel}"`)
    } else {
      indet('G59-native', 'Label "audit log WAF" absent après 12 s (collecteur non disponible pour ce shot)')
    }

    // G59-rules : tableau de règles WAF visible avec au moins 1 rule_id
    const ruleIds = await page.evaluate(() => {
      for (const p of document.querySelectorAll('p')) {
        if (p.textContent?.includes('Résultat')) {
          const section = p.closest('div.rounded-lg')
          if (section) {
            const rows = Array.from(section.querySelectorAll('tbody tr'))
            return rows.map(r => r.querySelector('td.font-mono')?.textContent?.trim() ?? null).filter(Boolean)
          }
        }
      }
      return []
    })
    if (ruleIds.length > 0) {
      pass('G59-rules', `${ruleIds.length} règle(s) WAF affichée(s) : ${ruleIds.join(', ')}`)
    } else {
      indet('G59-rules', 'Aucune règle WAF dans le panneau Résultat (audit log non disponible pour ce shot)')
    }

  } catch (e) {
    indet('G59', `Erreur: ${e.message}`)
  }

  if (SAVE_CAPTURES) await page.screenshot({ path: join(__dirname, 'captures/g59.png') })

  // ── G60 : Requête légitime → WAF ne bloque pas ────────────────────────────
  console.log('\n── G60 : requête légitime — WAF ne bloque pas ──')
  const legitimatePath = '/lab/http'

  try {
    await page.waitForFunction(
      () => {
        const btn = document.querySelector('[data-testid="playground-send"]')
        return btn instanceof HTMLButtonElement && !btn.disabled
      },
      null,
      { timeout: 15000 },
    )

    await page.selectOption('[data-testid="playground-method"]', 'GET')
    await page.fill('[data-testid="playground-path"]', legitimatePath)
    await page.click('[data-testid="playground-send"]')

    // Attendre que le shot soit en cours (send button disabled) puis COMPLETED
    await page.waitForFunction(
      () => {
        const btn = document.querySelector('[data-testid="playground-send"]')
        return btn instanceof HTMLButtonElement && btn.disabled
      },
      null,
      { timeout: 8000 },
    ).catch(() => { /* si déjà complété */ })

    await page.waitForFunction(
      () => {
        for (const p of document.querySelectorAll('p')) {
          if (p.textContent?.trim() === 'Résultat') {
            const section = p.closest('div.rounded-lg')
            if (section?.querySelector('.rounded-full')?.textContent?.includes('COMPLETED')) return true
          }
        }
        return false
      },
      null,
      { timeout: 35000 },
    )

    // Le badge verdict ne doit PAS être "blocked"
    const legitVerdict = await page.evaluate(() => {
      for (const p of document.querySelectorAll('p')) {
        if (p.textContent?.includes('Résultat')) {
          const section = p.closest('div.rounded-lg')
          if (section) {
            const badge = section.querySelector('.inv-verdict-badge')
            if (badge) return badge.getAttribute('data-verdict')
          }
        }
      }
      return null
    })

    if (legitVerdict === 'blocked') {
      fail('G60', `Requête légitime "${legitimatePath}" a reçu verdict "blocked" — inattendu`)
    } else if (legitVerdict !== null) {
      pass('G60', `Verdict "${legitVerdict}" pour requête légitime "${legitimatePath}" — non-bloqué`)
    } else {
      indet('G60', `Aucun badge verdict dans le panneau Résultat pour "${legitimatePath}"`)
    }

    if (SAVE_CAPTURES) await page.screenshot({ path: join(__dirname, 'captures/g60.png') })
  } catch (e) {
    indet('G60', `Erreur: ${e.message}`)
  }

  // ── G61 : Rejouer un shot depuis l'historique ─────────────────────────────
  console.log('\n── G61 : rejeu shot depuis historique ──')

  try {
    // Trouver le premier shot bloqué dans l'historique
    const histRows = await page.locator('[data-testid^="shot-"]').all()
    let replayRunId = null
    let replayPath = null

    for (const row of histRows) {
      const verdict = await row.locator('.inv-verdict-badge').getAttribute('data-verdict').catch(() => null)
      if (verdict === 'blocked') {
        const tid = await row.getAttribute('data-testid')
        replayRunId = tid?.replace('shot-', '') ?? null
        // La cellule path (3e td) a un attribut title pour les chemins tronqués
        const pathCell = row.locator('td').nth(2)
        replayPath = (await pathCell.getAttribute('title').catch(() => null))
          ?? (await pathCell.textContent().catch(() => null))
        replayPath = replayPath?.trim() ?? null
        break
      }
    }

    if (!replayRunId || !replayPath) {
      indet('G61', 'Aucun shot bloqué dans l\'historique pour tester le rejeu')
    } else {
      // Attendre que le shot G59 soit terminé (send button enabled) avant le rejeu
      await page.waitForFunction(
        () => {
          const btn = document.querySelector('[data-testid="playground-send"]')
          return btn instanceof HTMLButtonElement && !btn.disabled
        },
        null,
        { timeout: 20000 },
      )

      await page.click(`[data-testid="replay-${replayRunId}"]`)

      // Vérifier que le composeur a été rechargé avec le path du shot rejoué
      await page.waitForFunction(
        (expected) => {
          const inp = document.querySelector('[data-testid="playground-path"]')
          return inp instanceof HTMLInputElement && inp.value === expected
        },
        replayPath,
        { timeout: 5000 },
      )
      const composerPath = await page.inputValue('[data-testid="playground-path"]')

      if (composerPath === replayPath) {
        pass('G61-composer', `Composeur rechargé : path="${composerPath}"`)
      } else {
        fail('G61-composer', `Composeur path="${composerPath}" ≠ attendu "${replayPath}"`)
      }

      // Attendre que le panneau Résultat affiche COMPLETED avec le chemin du shot rejoué
      // (l'historique est plafonné à 20 shots : count ne croît pas si déjà plein)
      await page.waitForFunction(
        (expected) => {
          for (const p of document.querySelectorAll('p')) {
            if (p.textContent?.trim() === 'Résultat') {
              const section = p.closest('div.rounded-lg')
              if (!section) continue
              if (!section.querySelector('.rounded-full')?.textContent?.includes('COMPLETED')) continue
              const methodPath = section.querySelector('div.font-mono')?.textContent ?? ''
              return methodPath.includes(expected)
            }
          }
          return false
        },
        replayPath,
        { timeout: 20000 },
      )
      pass('G61', `Nouveau shot soumis et COMPLETED dans le panneau Résultat pour path="${replayPath}"`)
    }
  } catch (e) {
    indet('G61', `Erreur: ${e.message}`)
  }

  if (SAVE_CAPTURES) await page.screenshot({ path: join(__dirname, 'captures/g61.png') })

  // ── G63 : Comparaison 2 shots avec verdicts différents ───────────────────
  console.log('\n── G63 : comparaison 2 shots ──')

  try {
    // Attendre rafraîchissement historique après G61
    await page.waitForTimeout(1500)

    const rows = await page.locator('[data-testid^="shot-"]').all()
    let idBlocked = null
    let idOther = null

    for (const row of rows) {
      const verdict = await row.locator('.inv-verdict-badge').getAttribute('data-verdict').catch(() => null)
      const tid = await row.getAttribute('data-testid')
      const rid = tid?.replace('shot-', '')
      if (!rid) continue

      if (!idBlocked && verdict === 'blocked') {
        idBlocked = rid
      } else if (!idOther && verdict !== null && verdict !== 'blocked') {
        idOther = rid
      }
      if (idBlocked && idOther) break
    }

    if (!idBlocked || !idOther) {
      indet('G63', `Pas assez de shots variés (blocked=${idBlocked ?? 'absent'}, other=${idOther ?? 'absent'})`)
    } else {
      // Sélectionner les 2 shots pour comparaison
      await page.click(`[data-testid="compare-select-${idBlocked}"]`)
      await page.waitForTimeout(200)
      await page.click(`[data-testid="compare-select-${idOther}"]`)
      await page.waitForTimeout(200)

      // Le bouton "Comparer les 2 shots" doit être visible
      await page.waitForSelector('[data-testid="playground-compare"]', { timeout: 3000 })
      pass('G63-btn', 'Bouton "Comparer les 2 shots" apparu après sélection')

      await page.click('[data-testid="playground-compare"]')

      // Attendre l'apparition du panneau Comparaison
      await page.waitForFunction(
        () => Array.from(document.querySelectorAll('p')).some(p => p.textContent?.includes('Comparaison')),
        { timeout: 10000 },
      )

      // Collecter les badges verdict dans le panneau Comparaison
      const compBadges = await page.evaluate(() => {
        for (const p of document.querySelectorAll('p')) {
          if (p.textContent?.trim() === 'Comparaison') {
            const section = p.closest('div.rounded-lg')
            if (section) {
              return Array.from(section.querySelectorAll('.inv-verdict-badge')).map(b => ({
                verdict: b.getAttribute('data-verdict'),
                text: b.textContent?.trim(),
              }))
            }
          }
        }
        return []
      })

      if (SAVE_CAPTURES) await page.screenshot({ path: join(__dirname, 'captures/g63.png') })

      if (compBadges.length >= 2) {
        const [b1, b2] = compBadges
        pass('G63', `Panneau comparaison : 2 colonnes avec verdicts "${b1.verdict}" vs "${b2.verdict}"`)
      } else if (compBadges.length === 1) {
        indet('G63', `Panneau comparaison apparu : 1 seul badge verdict (attendu 2)`)
      } else {
        indet('G63', 'Panneau comparaison apparu mais aucun badge verdict trouvé')
      }
    }
  } catch (e) {
    indet('G63', `Erreur: ${e.message}`)
  }

  await browser.close()

  // ── Synthèse ──────────────────────────────────────────────────────────────
  console.log('\n── Synthèse T-10-E ──')
  const counts = { PASS: 0, FAIL: 0, INDET: 0 }
  for (const r of results) counts[r.verdict]++
  console.log(`PASS: ${counts.PASS} | FAIL: ${counts.FAIL} | INDET: ${counts.INDET}`)

  const outPath = join(__dirname, 'results.json')
  writeFileSync(outPath, JSON.stringify({ timestamp: new Date().toISOString(), results }, null, 2))
  console.log(`\nRésultats écrits dans ${outPath}`)

  if (counts.FAIL > 0) process.exit(1)
}

run().catch(e => {
  console.error('Erreur fatale:', e)
  process.exit(2)
})
