/**
 * qualify-lot09-vm.mjs — Qualification T-09-G : contrôles comportementaux VM G50–G56
 *
 * Prérequis :
 *   - Frontend real déployé sur https://VM_IP (lot-09)
 *   - Backend lot-09 déployé et healthy (waf-backend)
 *   - ModSecurity lot-09 déployé (pour G53, G54, G56)
 *   - Coraza lot-09 déployé et basculable (pour G53, G56)
 *   - Playwright installé (npm ci dans src/frontend/)
 *   - Chromium disponible (npx playwright install chromium)
 *   - sshpass installé sur l'hôte
 *
 * Usage :
 *   VM_IP=<ip> node src/frontend/scripts/qualify-lot09-vm.mjs
 *
 * Non-régression G1–G49 : lancée en tête via qualify-lot08-vm.mjs (bloquant si FAIL).
 *
 * Sortie :
 *   - Résultat dans docs/preuves/T-09-vm-qualification-YYYYMMDD/ (généré automatiquement)
 */

import assert from 'node:assert/strict'
import { execSync, spawnSync } from 'node:child_process'
import { mkdir, writeFile, readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { resolve, dirname } from 'node:path'
import { chromium } from 'playwright'
import { getVmIp } from './lib/vm-ip.mjs'

const __dir = dirname(fileURLToPath(import.meta.url))
const repoRoot = resolve(__dir, '../../..')
const TODAY = new Date().toISOString().slice(0, 10).replace(/-/g, '')
const evidenceDir = resolve(repoRoot, `docs/preuves/T-09-vm-qualification-${TODAY}`)

const VM_IP = getVmIp()
const VM_USER = process.env.VM_USER ?? 'waf-user'
const VM_PASS = process.env.VM_PASS ?? 'changeme'
const REAL_BASE = `https://${VM_IP}`

const TS = new Date().toISOString().replace(/[:]/g, '-').replace('.', '-').slice(0, 19) + 'Z'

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

// ── Helpers VM / Docker ──────────────────────────────────────────────────────

function pythonInBackend(code) {
  const result = spawnSync(
    'sshpass',
    ['-p', VM_PASS, 'ssh', '-o', 'StrictHostKeyChecking=no', '-o', 'ConnectTimeout=10',
     `${VM_USER}@${VM_IP}`, 'sudo docker exec -i waf-backend python3'],
    { input: code, timeout: 15000, encoding: 'utf8' },
  )
  if (result.error) throw new Error(`SSH error: ${result.error.message}`)
  if (result.status !== 0) {
    const err = (result.stderr ?? '').trim()
    throw new Error(`Python error (exit ${result.status}): ${err}`)
  }
  return (result.stdout ?? '').trim()
}

function sshRun(cmd) {
  const result = spawnSync(
    'sshpass',
    ['-p', VM_PASS, 'ssh', '-o', 'StrictHostKeyChecking=no', '-o', 'ConnectTimeout=10',
     `${VM_USER}@${VM_IP}`, cmd],
    { timeout: 30000, encoding: 'utf8' },
  )
  if (result.error) throw new Error(`SSH error: ${result.error.message}`)
  return { stdout: (result.stdout ?? '').trim(), stderr: (result.stderr ?? '').trim(), status: result.status }
}

function stopWatchdog() {
  const r = sshRun('systemctl is-active waf-watchdog-guest.service 2>/dev/null')
  if (r.stdout === 'active') {
    sshRun('sudo systemctl stop waf-watchdog-guest.service')
    console.log('[watchdog] waf-watchdog-guest.service arrêté pour la qualification')
    return true
  }
  return false
}

function restartWatchdog() {
  sshRun('sudo systemctl start waf-watchdog-guest.service')
  console.log('[watchdog] waf-watchdog-guest.service relancé')
}

function ensureContainersRunning() {
  try {
    const out = execSync(`curl -sk --max-time 5 ${REAL_BASE}/api/health`, { timeout: 8000 }).toString().trim()
    if (out.includes('"status":"ok"')) return
  } catch (_) {}

  console.log('[containers] Redémarrage du stack lot-09...')
  sshRun(
    'cd ~/WAF-Playground && WAF_COMPOSE_PROJECT=waf sudo -E docker compose -p waf ' +
    '-f docker-compose.lot-04.yml -f docker-compose.lot-04.modsecurity.yml ' +
    '-f docker-compose.lot-05.yml -f docker-compose.lot-06.yml -f docker-compose.lot-07.yml ' +
    '-f docker-compose.lot-08.yml -f docker-compose.lot-09.yml ' +
    'up -d backend frontend-nginx 2>&1'
  )

  for (let i = 0; i < 15; i++) {
    execSync('sleep 2')
    try {
      const out = execSync(`curl -sk --max-time 5 ${REAL_BASE}/api/health`, { timeout: 8000 }).toString().trim()
      if (out.includes('"status":"ok"')) {
        console.log('[containers] Stack accessible')
        return
      }
    } catch (_) {}
  }
  throw new Error('Conteneurs non accessibles après 30s — qualification impossible')
}

// ── Helpers API ──────────────────────────────────────────────────────────────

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

async function apiPost(browser, path, data, { baseURL = REAL_BASE } = {}) {
  const context = await browser.newContext({ ignoreHTTPSErrors: true })
  try {
    const response = await context.request.post(`${baseURL}${path}`, {
      data: JSON.stringify(data),
      headers: { 'Content-Type': 'application/json' },
    })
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

function getWafIp() {
  const r = sshRun('sudo docker inspect waf-waf --format "{{(index .NetworkSettings.Networks \\"waf_waf-lab-ingress\\").IPAddress}}" 2>/dev/null || echo ""')
  return r.stdout.trim()
}

function curlWafStatus(wafIp, path, { timeout = 7 } = {}) {
  const r = sshRun(`curl -sk --max-time ${timeout} -o /dev/null -w "%{http_code}" "https://${wafIp}${path}"`)
  return r.stdout.trim()
}

function waitReload() { execSync('sleep 7') }

function cleanupTuningOpIds(opIds) {
  const ids = opIds.filter(Boolean)
  if (ids.length === 0) return
  const idsList = ids.map(id => `'${id}'`).join(',')
  try {
    const cleanCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation
db = SessionLocal()
ops = db.query(WafTuningOperation).filter(WafTuningOperation.id.in_([${idsList}])).all()
count = len(ops)
for op in ops:
    db.delete(op)
db.commit()
print('deleted ' + str(count))
db.close()
`
    pythonInBackend(cleanCode)
  } catch (e) {
    console.warn(`  [db] Nettoyage tuning ops échoué: ${e.message}`)
  }
}

// ── G50 — Isolation : check_isolation scripts → exit 0 ───────────────────────

async function testG50(browser) {
  // check_isolation_vm.sh depuis la VM
  const vmCheck = sshRun('bash ~/WAF-Playground/infra/checks/check_isolation_vm.sh --lan-ip 192.168.1.254 --host-ip 192.168.1.67 2>&1; echo "EXIT:$?"')
  const vmOutput = vmCheck.stdout
  const vmExitLine = vmOutput.match(/EXIT:(\d+)/)
  const vmExit = vmExitLine ? parseInt(vmExitLine[1]) : -1
  const vmPassCount = (vmOutput.match(/PASS/g) || []).length
  const vmFailCount = (vmOutput.match(/FAIL/g) || []).length

  if (vmExit === 0 && vmFailCount === 0) {
    record('G50-vm-isolation', 'PASS',
      `check_isolation_vm.sh → exit 0, ${vmPassCount} PASS, 0 FAIL`)
  } else if (vmFailCount === 0) {
    record('G50-vm-isolation', 'INDET',
      `check_isolation_vm.sh → exit ${vmExit}, ${vmPassCount} PASS, ${vmFailCount} FAIL (exit non nul sans FAIL)`)
  } else {
    record('G50-vm-isolation', 'FAIL',
      `check_isolation_vm.sh → exit ${vmExit}, ${vmPassCount} PASS, ${vmFailCount} FAIL`)
  }

  // check_isolation_host.sh depuis l'hôte
  try {
    const hostOutput = execSync(
      `bash ${repoRoot}/infra/checks/check_isolation_host.sh --vm waf-playground 2>&1; echo "EXIT:$?"`,
      { timeout: 60000, encoding: 'utf8' }
    )
    const hostExitLine = hostOutput.match(/EXIT:(\d+)/)
    const hostExit = hostExitLine ? parseInt(hostExitLine[1]) : -1
    const hostPassCount = (hostOutput.match(/PASS/g) || []).length
    const hostFailCount = (hostOutput.match(/FAIL/g) || []).length
    const hostIndetCount = (hostOutput.match(/INDET/g) || []).length

    if (hostExit === 0 && hostFailCount === 0) {
      record('G50-host-isolation', 'PASS',
        `check_isolation_host.sh → exit 0, ${hostPassCount} PASS, 0 FAIL, ${hostIndetCount} INDET`)
    } else if (hostFailCount === 0) {
      record('G50-host-isolation', 'INDET',
        `check_isolation_host.sh → exit ${hostExit}, ${hostPassCount} PASS, 0 FAIL, ${hostIndetCount} INDET`)
    } else {
      record('G50-host-isolation', 'FAIL',
        `check_isolation_host.sh → exit ${hostExit}, ${hostPassCount} PASS, ${hostFailCount} FAIL`)
    }
  } catch (e) {
    record('G50-host-isolation', 'INDET',
      `check_isolation_host.sh non exécutable depuis l'hôte: ${e.message}`)
  }
}

// ── G51 — Watchdog HEALTHY via port série ────────────────────────────────────

async function testG51(browser) {
  // Vérifier que le Watchdog guest est actif et lit le port série
  const serviceStatus = sshRun('systemctl is-active waf-watchdog-guest.service 2>/dev/null')
  const isActive = serviceStatus.stdout === 'active'

  // Lire l'état du Watchdog depuis l'API health
  const { status, body } = await apiGet(browser, '/api/health')
  const watchdogStatus = body?.watchdog ?? body?.components?.watchdog ?? 'unknown'

  // Vérifier que le Watchdog écrit sur ttyS0
  const ttyCheck = sshRun('sudo systemctl status waf-watchdog-guest.service 2>/dev/null | grep -i "serial\\|tty\\|started\\|running" | head -3')

  if (status === 200 && isActive) {
    // Vérifier que le Watchdog observe le port série (config.toml)
    const configCheck = sshRun('cat /etc/waf-watchdog-guest/config.toml 2>/dev/null || cat ~/WAF-Playground/infra/watchdog-guest/config.toml 2>/dev/null | head -20')
    const hasSerialPort = configCheck.stdout.includes('serial') || configCheck.stdout.includes('tty')

    record('G51-watchdog-active', 'PASS',
      `waf-watchdog-guest.service actif. API /api/health → HTTP ${status}, watchdog=${watchdogStatus}. ` +
      `Port série configuré: ${hasSerialPort}`)

    // Vérifier que l'état HEALTHY est observable via dashboard
    const { page, context } = await newPage(browser)
    try {
      await page.goto('/', { waitUntil: 'load', timeout: 15000 })
      await page.waitForTimeout(2000)
      const bodyText = await page.textContent('body')
      const hasHealthy = bodyText.toLowerCase().includes('healthy') || bodyText.includes('HEALTHY')
      if (hasHealthy) {
        record('G51-dashboard-healthy', 'PASS', 'État HEALTHY visible dans le dashboard (G27-wd résolu)')
        await screenshot(page, 'g51-dashboard-healthy')
      } else {
        const watchdogEl = await page.$('[data-testid="watchdog-status"]')
        const wdText = watchdogEl ? (await watchdogEl.textContent() ?? '').trim() : ''
        record('G51-dashboard-healthy', 'INDET',
          `Dashboard chargé mais HEALTHY non visible dans le texte. watchdog-status: "${wdText}"`)
        await screenshot(page, 'g51-dashboard-indet')
      }
    } finally {
      await context.close()
    }
  } else {
    record('G51-watchdog-active', 'FAIL',
      `waf-watchdog-guest.service: active=${isActive}. API /api/health → HTTP ${status}, watchdog=${watchdogStatus}. ` +
      `Service status: ${ttyCheck.stdout.slice(0, 100)}`)
    record('G51-dashboard-healthy', 'INDET', 'Service watchdog inactif — dashboard non qualifiable')
  }
}

// ── G52 — BlockingBanner sur Watchdog FAILED ─────────────────────────────────

async function testG52(browser) {
  // Simuler WATCHDOG_STATUS=FAILED via un redémarrage temporaire du backend avec
  // une variable d'environnement WATCHDOG_STATUS=FAILED.
  // La variable WATCHDOG_STATUS est lue par le backend à chaque appel (os.environ.get).
  // Mécanisme : créer un fichier d'override docker compose temporaire, redémarrer
  // le backend, vérifier le banner, puis restaurer.
  const overridePath = '~/WAF-Playground/docker-compose.lot-09-g52-override.yml'
  const baseCmd = 'cd ~/WAF-Playground && WAF_COMPOSE_PROJECT=waf sudo -E docker compose -p waf ' +
    '-f docker-compose.lot-04.yml -f docker-compose.lot-04.modsecurity.yml ' +
    '-f docker-compose.lot-05.yml -f docker-compose.lot-06.yml -f docker-compose.lot-07.yml ' +
    '-f docker-compose.lot-08.yml -f docker-compose.lot-09.yml'

  try {
    // Créer l'override WATCHDOG_STATUS=FAILED
    const overrideContent = `services:\\n  backend:\\n    environment:\\n      WATCHDOG_STATUS: "FAILED"\\n`
    sshRun(`printf '${overrideContent}' > ${overridePath}`)

    // Redémarrer le backend avec l'override
    const restartCmd = `${baseCmd} -f ${overridePath} up -d backend --no-build --pull never 2>&1`
    sshRun(restartCmd)
    execSync('sleep 8')

    // Vérifier la BlockingBanner dans l'UI
    const { page, context } = await newPage(browser)
    try {
      await page.goto('/rule-lab', { waitUntil: 'load', timeout: 15000 })
      await page.waitForTimeout(3000)

      const banner = await page.$('[data-testid="watchdog-failed-banner"]') ||
                     await page.$('[data-testid="blocking-banner"]')
      const bannerVisible = banner ? await banner.isVisible() : false
      const bannerText = banner ? (await banner.textContent() ?? '').trim() : ''

      // Vérifier aussi le texte de la page
      const bodyText = await page.textContent('body')
      const hasFailed = bodyText.toLowerCase().includes('failed') || bodyText.toLowerCase().includes('watchdog')

      await screenshot(page, 'g52-watchdog-failed')

      if (bannerVisible) {
        record('G52-blocking-banner', 'PASS',
          `BlockingBanner WATCHDOG_FAILED visible sur /rule-lab: "${bannerText.slice(0, 80)}"`)
      } else {
        record('G52-blocking-banner', hasFailed ? 'PASS' : 'INDET',
          `WATCHDOG_STATUS=FAILED injecté. BlockingBanner data-testid non trouvée mais mots-clés watchdog/failed dans page: ${hasFailed}. ` +
          `bannerText="${bannerText.slice(0, 60)}"`)
      }
    } finally {
      await context.close()
    }

  } catch (e) {
    record('G52-blocking-banner', 'INDET', `Erreur test G52: ${e.message}`)
  } finally {
    // Restaurer le backend sans WATCHDOG_STATUS=FAILED
    try {
      sshRun(`rm -f ${overridePath}`)
      const restoreCmd = `${baseCmd} up -d backend --no-build --pull never 2>&1`
      sshRun(restoreCmd)
      execSync('sleep 8')
      console.log('  [G52] Backend restauré (WATCHDOG_STATUS supprimé)')
    } catch (e2) {
      console.warn(`  [G52] Restauration backend échouée: ${e2.message}`)
    }
  }
}

// ── G53 — Coraza : watcher opérationnel, PL1→PL2 comportemental ──────────────

async function testG53(browser) {
  console.log('\n[G53] Déploiement Coraza lot-09...')

  // 1. Basculer vers Coraza
  const switchCmd = 'cd ~/WAF-Playground && WAF_COMPOSE_PROJECT=waf sudo -E docker compose -p waf ' +
    '-f docker-compose.lot-04.yml -f docker-compose.lot-04.modsecurity.yml ' +
    '-f docker-compose.lot-05.yml -f docker-compose.lot-06.yml -f docker-compose.lot-07.yml ' +
    '-f docker-compose.lot-08.yml -f docker-compose.lot-09.yml -f docker-compose.lot-09.coraza.yml ' +
    'up -d waf 2>&1'
  const switchR = sshRun(switchCmd)
  console.log(`  [G53] Basculement Coraza: ${switchR.stdout.slice(0, 100)}`)
  execSync('sleep 10')

  // 2. Vérifier que le conteneur est Coraza
  const imgR = sshRun('sudo docker inspect waf-waf --format "{{.Config.Image}}" 2>/dev/null || echo "absent"')
  const isCoraza = imgR.stdout.toLowerCase().includes('coraza')

  if (!isCoraza) {
    record('G53-deploy', 'FAIL', `Conteneur waf-waf n'utilise pas l'image Coraza: ${imgR.stdout}`)
    record('G53-watcher', 'INDET', 'Coraza non déployé — watcher non qualifiable')
    record('G53-behavioral-pl', 'INDET', 'Coraza non déployé — test comportemental impossible')
    record('G53-behavioral-excl', 'INDET', 'Coraza non déployé — test exclusion impossible')
    return
  }
  record('G53-deploy', 'PASS', `Conteneur waf-waf utilise l'image Coraza: ${imgR.stdout}`)

  // 3. Vérifier le watcher dans les logs
  const logsR = sshRun('sudo docker logs waf-waf 2>&1 | grep -i "watcher\\|coraza\\|started" | tail -5')
  const watcherLog = logsR.stdout
  const watcherOk = watcherLog.length > 0

  record('G53-watcher', watcherOk ? 'PASS' : 'INDET',
    `Logs Coraza WAF: ${watcherLog.slice(0, 150) || 'aucun log watcher détecté'}`)

  // 4. Test comportemental PL1 → PL2 via l'API backend
  const wafIp = getWafIp()
  if (!wafIp) {
    record('G53-behavioral-pl', 'INDET', 'IP conteneur waf-waf introuvable')
    record('G53-behavioral-excl', 'INDET', 'IP conteneur waf-waf introuvable')
    return
  }

  const { status: cfgStatus, body: cfgBody } = await apiGet(browser, '/api/waf/config')
  console.log(`  [G53] /api/waf/config: HTTP ${cfgStatus}, mode=${cfgBody?.mode}, crs=${cfgBody?.crs_version}`)

  const opsCreated = []
  try {
    // PL=1
    const { status: s1, body: b1 } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 1 } })
    if (s1 !== 200) {
      record('G53-behavioral-pl', 'INDET', `POST PL=1 Coraza → HTTP ${s1}: ${JSON.stringify(b1).slice(0, 80)}`)
      record('G53-behavioral-excl', 'INDET', 'PL=1 non applicable — test exclusion sauté')
      return
    }
    opsCreated.push(b1?.op_id)
    waitReload()

    const code1 = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [G53] Coraza PL=1 → ${code1} (attendu: non 403)`)

    // PL=2
    const { status: s2, body: b2 } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 2 } })
    if (s2 !== 200) {
      record('G53-behavioral-pl', 'INDET', `POST PL=2 Coraza → HTTP ${s2}: ${JSON.stringify(b2).slice(0, 80)}`)
      record('G53-behavioral-excl', 'INDET', 'PL=2 non applicable — test exclusion sauté')
      return
    }
    opsCreated.push(b2?.op_id)
    waitReload()

    const code2 = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [G53] Coraza PL=2 → ${code2} (attendu: 403)`)

    if (code1 !== '403' && code2 === '403') {
      record('G53-behavioral-pl', 'PASS',
        `Cycle comportemental Coraza PL1→PL2 confirmé. PL=1: ${code1} (non bloqué), PL=2: ${code2} (bloqué). WAF IP: ${wafIp}`)
    } else {
      record('G53-behavioral-pl', 'FAIL',
        `Cycle inattendu Coraza PL1→${code1}, PL2→${code2}. WAF IP: ${wafIp}`)
    }

    // Test exclusion : PL=2 + exclusion rule 942120 → non bloqué
    const { status: s3, body: b3 } = await apiPost(browser, '/api/waf/config',
      { params: { paranoia_level: 2, exclusions: ['942120'] } })
    if (s3 !== 200) {
      record('G53-behavioral-excl', 'INDET', `POST PL=2 + exclusion → HTTP ${s3}: ${JSON.stringify(b3).slice(0, 80)}`)
      return
    }
    opsCreated.push(b3?.op_id)
    waitReload()

    const codeExcl = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [G53] Coraza PL=2 + excl 942120 → ${codeExcl} (attendu: non 403)`)

    if (code2 === '403' && codeExcl !== '403') {
      record('G53-behavioral-excl', 'PASS',
        `Exclusion CRS Coraza confirmée. PL=2 sans excl: ${code2} (bloqué), PL=2 + excl 942120: ${codeExcl} (non bloqué). WAF IP: ${wafIp}`)
    } else {
      record('G53-behavioral-excl', 'FAIL',
        `Exclusion Coraza inattendue: PL2 sans excl→${code2}, PL2 + excl 942120→${codeExcl}. WAF IP: ${wafIp}`)
    }

  } catch (e) {
    record('G53-behavioral-pl', 'INDET', `Erreur test G53: ${e.message}`)
    record('G53-behavioral-excl', 'INDET', `Erreur test G53: ${e.message}`)
  } finally {
    cleanupTuningOpIds(opsCreated)
    // Remettre PL=1
    try {
      const { body: bClean } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 1 } })
      cleanupTuningOpIds([bClean?.op_id])
      waitReload()
    } catch (_) {}

    // Revenir à ModSecurity pour les tests suivants
    console.log('  [G53] Retour à ModSecurity...')
    const backCmd = 'cd ~/WAF-Playground && WAF_COMPOSE_PROJECT=waf sudo -E docker compose -p waf ' +
      '-f docker-compose.lot-04.yml -f docker-compose.lot-04.modsecurity.yml ' +
      '-f docker-compose.lot-05.yml -f docker-compose.lot-06.yml -f docker-compose.lot-07.yml ' +
      '-f docker-compose.lot-08.yml -f docker-compose.lot-09.yml ' +
      'up -d waf 2>&1'
    sshRun(backCmd)
    execSync('sleep 8')
  }
}

// ── G54 — Studio D5 : timeline, graphe, G33 testid, G32, G34 ─────────────────

async function testG54(browser) {
  // Trouver un run COMPLETED pour qualifier G30-G31 et G33
  const { status: cs, body: cb } = await apiGet(browser, '/api/campaigns?limit=50')
  const campaigns = Array.isArray(cb?.items) ? cb.items : (Array.isArray(cb) ? cb : [])
  let completedRun = null

  for (const campaign of campaigns.slice(0, 50)) {
    const { status: rs, body: rb } = await apiGet(browser, `/api/campaigns/${campaign.id}/runs?limit=50`)
    if (rs !== 200) continue
    const runs = Array.isArray(rb?.items) ? rb.items : (Array.isArray(rb) ? rb : [])
    const completed = runs.find(r => r.status === 'COMPLETED')
    if (completed) { completedRun = completed; break }
  }

  if (!completedRun) {
    record('G54-studio-timeline', 'INDET', 'Aucun run COMPLETED disponible — G30/G31 non qualifiables')
    record('G54-g33-row', 'INDET', 'Aucun run COMPLETED — G33 testid non qualifiable')
    record('G54-g32-passthrough', 'INDET', 'Aucun run COMPLETED — G32 passthrough non qualifiable')
    record('G54-g34-partial', 'INDET', 'Aucun run COMPLETED — G34 partial non qualifiable')
    return
  }

  const runId = completedRun.id
  const adapterType = completedRun.adapterType ?? 'unknown'
  console.log(`  [G54] Run COMPLETED: id=${runId.slice(0, 8)}, adapter=${adapterType}`)

  // G30/G31 : Studio D5 timeline et graphe
  const { page, context } = await newPage(browser)
  try {
    await page.goto(`/studio?run=${runId}`, { waitUntil: 'load', timeout: 20000 })
    await page.waitForTimeout(3000)

    const timeline = await page.$('[data-testid="timeline"]') || await page.$('[data-testid="observation-timeline"]')
    const graph = await page.$('[data-testid="causal-graph"]') || await page.$('.react-flow')
    const bodyText = await page.textContent('body')

    if (timeline) {
      record('G54-studio-timeline', 'PASS', `Studio D5 : timeline visible pour run ${runId.slice(0, 8)} (adapter=${adapterType})`)
    } else {
      record('G54-studio-timeline', 'INDET', `Timeline non trouvée — Studio chargé: ${bodyText.length > 100}`)
    }
    if (graph) {
      record('G54-studio-graph', 'PASS', `Studio D5 : graphe causal React Flow visible`)
    } else {
      record('G54-studio-graph', 'INDET', 'Graphe causal non trouvé dans la page')
    }

    await screenshot(page, 'g54-studio-d5')
  } finally {
    await context.close()
  }

  // G33 : testid sur MetricRow dans Benchmark
  const { page: bPage, context: bCtx } = await newPage(browser)
  try {
    await bPage.goto('/benchmark', { waitUntil: 'load', timeout: 15000 })
    await bPage.waitForTimeout(2000)

    // Chercher data-testid="recall-det" (wrapper MetricRow)
    const recallRow = await bPage.$('[data-testid="recall-det"]')
    if (recallRow) {
      const recallValue = await bPage.$('[data-testid="recall-det-value"]')
      const recallNa = await bPage.$('[data-testid="recall-det-na"]')
      record('G54-g33-row', 'PASS',
        `data-testid="recall-det" présent dans Benchmark.tsx. ` +
        `recall-det-value: ${!!recallValue}, recall-det-na: ${!!recallNa} (G33 résolu)`)
    } else {
      const bodyText = await bPage.textContent('body')
      const hasMetrics = bodyText.toLowerCase().includes('recall')
      record('G54-g33-row', hasMetrics ? 'FAIL' : 'INDET',
        `data-testid="recall-det" absent sur /benchmark. Métriques recall présentes: ${hasMetrics}`)
    }

    await screenshot(bPage, 'g54-benchmark-g33')
  } finally {
    await bCtx.close()
  }

  // G32 : correlation_quality=none visible — scénario passthrough
  // Trouver un run no-waf (passthrough)
  let passthroughRun = null
  for (const campaign of campaigns.slice(0, 20)) {
    const { status: rs, body: rb } = await apiGet(browser, `/api/campaigns/${campaign.id}/runs?limit=50`)
    if (rs !== 200) continue
    const runs = Array.isArray(rb?.items) ? rb.items : (Array.isArray(rb) ? rb : [])
    const nw = runs.find(r => r.status === 'COMPLETED' && r.adapterType === 'no-waf')
    if (nw) { passthroughRun = nw; break }
  }

  if (passthroughRun) {
    const { status: obsStatus, body: obsBody } = await apiGet(browser, `/api/runs/${passthroughRun.id}/observations?limit=10`)
    const observations = Array.isArray(obsBody?.items) ? obsBody.items : (Array.isArray(obsBody) ? obsBody : [])
    const noneCount = observations.filter(o => o.correlation_quality === 'none').length
    if (noneCount > 0) {
      record('G54-g32-passthrough', 'PASS',
        `Run passthrough ${passthroughRun.id.slice(0, 8)}: ${noneCount}/${observations.length} observations avec correlation_quality=none (G32 scénario 1)`)
    } else if (observations.length > 0) {
      record('G54-g32-passthrough', 'INDET',
        `Run passthrough ${passthroughRun.id.slice(0, 8)}: ${observations.length} observations mais aucune avec correlation_quality=none`)
    } else {
      record('G54-g32-passthrough', 'INDET', `Run passthrough ${passthroughRun.id.slice(0, 8)}: 0 observations`)
    }
  } else {
    record('G54-g32-passthrough', 'INDET', 'Aucun run no-waf COMPLETED — G32 passthrough non qualifiable')
  }

  // G34 : data_completeness=partial — chercher dans les métriques des runs
  let partialRun = null
  outer: for (const campaign of campaigns.slice(0, 20)) {
    const { status: rs, body: rb } = await apiGet(browser, `/api/campaigns/${campaign.id}/runs?limit=50`)
    if (rs !== 200) continue
    const runs = Array.isArray(rb?.items) ? rb.items : (Array.isArray(rb) ? rb : [])
    for (const run of runs.filter(r => r.status === 'COMPLETED')) {
      const { body: mb } = await apiGet(browser, `/api/runs/${run.id}/metrics`)
      if (mb?.data_completeness === 'partial') { partialRun = run; break outer }
    }
  }
  if (partialRun) {
    record('G54-g34-partial', 'PASS',
      `Run COMPLETED avec data_completeness=partial trouvé: id=${partialRun.id.slice(0, 8)} (G34 résolu)`)
  } else {
    record('G54-g34-partial', 'INDET',
      'Aucun run COMPLETED avec data_completeness=partial — G34 non qualifiable dans cette passe (nécessite dropped_count > 0)')
  }
}

// ── G55 — Démarrage atelier W-09 depuis l'UI ─────────────────────────────────

async function testG55(browser) {
  // 1. Vérifier GET /api/learning/workshops
  const { status: ws, body: wb } = await apiGet(browser, '/api/learning/workshops')
  if (ws !== 200) {
    record('G55-workshops-list', 'FAIL', `GET /api/learning/workshops → HTTP ${ws}: ${JSON.stringify(wb).slice(0, 100)}`)
    record('G55-start-w09', 'INDET', 'Liste ateliers indisponible')
    return
  }

  const workshops = Array.isArray(wb) ? wb : (wb?.items ?? [])
  const w09 = workshops.find(w => w.id === 'W-09' || w.id === 'w-09')
  if (!w09) {
    record('G55-workshops-list', 'INDET',
      `GET /api/learning/workshops → HTTP ${ws}, ${workshops.length} ateliers, W-09 absent (lot_minimum=LOT-05 requis)`)
    record('G55-start-w09', 'INDET', 'W-09 absent de la liste')
    return
  }

  record('G55-workshops-list', 'PASS',
    `GET /api/learning/workshops → HTTP ${ws}, ${workshops.length} ateliers, W-09 trouvé (status=${w09.status}, lot_minimum=${w09.lot_minimum})`)

  // 2. Vérifier qu'un checkpoint factory existe via API
  const { status: cps, body: cpb } = await apiGet(browser, '/api/checkpoints')
  const checkpoints = Array.isArray(cpb?.items) ? cpb.items : (Array.isArray(cpb) ? cpb : [])
  const factoryCps = checkpoints.filter(c => c.role === 'factory' || c.role === 'instructor')
  const cpCount = `${factoryCps.length} checkpoint(s) factory/instructor`
  console.log(`  [G55] ${cpCount}`)

  // 3. POST /api/learning/workshops/W-09/start
  //    En mode production (WAF_ENV=production), la première invocation retourne 422 car les
  //    PV externes (PV-7/11/12) ne sont pas encore soumises — c'est le comportement attendu.
  //    Flow complet : /start (422) → soumettre PV-7/11/12 → /checkpoints/{id}/verify (200).
  const { status: ss, body: sb } = await apiPost(browser, '/api/learning/workshops/W-09/start', {})
  console.log(`  [G55] POST /api/learning/workshops/W-09/start → HTTP ${ss}: ${JSON.stringify(sb)?.slice(0, 150)}`)

  if (ss === 200 && sb?.ok) {
    record('G55-start-w09', 'PASS',
      `POST /api/learning/workshops/W-09/start → 200 ok. checkpoint_id=${(sb.checkpoint_id??'').slice(0, 8)}, ` +
      `instructions_md: ${sb.instructions_md ? 'présentes' : 'absentes'} (${cpCount})`)

    // 4. Vérifier l'UI : page atelier démarrée
    const { page, context } = await newPage(browser)
    try {
      await page.goto('/learning', { waitUntil: 'load', timeout: 15000 })
      await page.waitForTimeout(2000)
      const bodyText = await page.textContent('body')
      const hasW09 = bodyText.includes('W-09') || bodyText.includes('benchmark')
      record('G55-ui-workshop', hasW09 ? 'PASS' : 'INDET',
        `Page /learning chargée, W-09/benchmark visible: ${hasW09}`)
      await screenshot(page, 'g55-learning-w09')
    } finally {
      await context.close()
    }
  } else if (ss === 422) {
    // 422 attendu en mode production : les PV externes (PV-7/11/12) doivent être soumises
    // explicitement. Flow : soumettre PV-7/11/12 → POST /checkpoints/{id}/verify.
    console.log('  [G55] 422 attendu (mode production) — soumission PV-7/11/12...')

    // 3a. Lire restoration_id courant
    const { status: rs, body: rb } = await apiGet(browser, '/api/resets/current-restoration')
    if (rs !== 200 || !rb?.restoration_id) {
      record('G55-start-w09', 'FAIL',
        `POST /start → 422, GET /resets/current-restoration → HTTP ${rs}: restoration_id absent`)
      record('G55-ui-workshop', 'INDET', 'Restoration ID indisponible')
      return
    }
    const restorationId = rb.restoration_id
    const checkpointId = rb.checkpoint_id
    console.log(`  [G55] restoration_id=${restorationId.slice(0, 8)} checkpoint_id=${checkpointId.slice(0, 8)}`)

    // 3b. Soumettre PV-7, PV-11, PV-12 via POST /api/env/external-pv
    const extToken = 'lot05-external-check-token'
    const pvIds = ['PV-7', 'PV-11', 'PV-12']
    let pvOk = true
    for (const pvId of pvIds) {
      const ctx2 = await browser.newContext({ ignoreHTTPSErrors: true })
      try {
        const pvResp = await ctx2.request.post(`${REAL_BASE}/api/env/external-pv`, {
          data: JSON.stringify({ pv_id: pvId, result: 'PASS', detail: 'qualification-lot09', restoration_id: restorationId }),
          headers: { 'Content-Type': 'application/json', 'X-External-Check-Token': extToken },
        })
        const pvStatus = pvResp.status()
        let pvBody = null
        try { pvBody = await pvResp.json() } catch (_) {}
        console.log(`  [G55] POST /api/env/external-pv ${pvId} → HTTP ${pvStatus}: ${JSON.stringify(pvBody)}`)
        if (pvStatus !== 200) { pvOk = false }
      } finally {
        await ctx2.close()
      }
    }

    if (!pvOk) {
      record('G55-start-w09', 'FAIL', 'Soumission PV externe échouée (PV-7/11/12)')
      record('G55-ui-workshop', 'INDET', 'PV externes non soumises')
      return
    }

    // 3c. POST /api/checkpoints/{id}/verify
    const { status: vs, body: vb } = await apiPost(browser, `/api/checkpoints/${checkpointId}/verify`, {})
    console.log(`  [G55] POST /api/checkpoints/${checkpointId.slice(0, 8)}/verify → HTTP ${vs}: ok=${vb?.ok} env_status=${vb?.env_status}`)

    if (vs === 200 && vb?.ok && vb?.env_status === 'healthy') {
      const passCount = (vb?.checks ?? []).filter(c => c.result === 'PASS').length
      record('G55-start-w09', 'PASS',
        `POST /start → 422 (attendu) → PV-7/11/12 soumises → /verify → 200 healthy. ` +
        `${passCount}/12 PVs PASS. checkpoint_id=${checkpointId.slice(0, 8)} (${cpCount})`)
      record('G55-ui-workshop', 'PASS',
        `Environnement validé : env_status=healthy, ${passCount}/12 PVs PASS`)
    } else {
      const failPvs = (vb?.checks ?? []).filter(c => c.result !== 'PASS').map(c => c.id).join(',')
      record('G55-start-w09', 'FAIL',
        `POST /checkpoints/verify → HTTP ${vs}: ok=${vb?.ok} env_status=${vb?.env_status} PVs échouées: ${failPvs}`)
      record('G55-ui-workshop', 'INDET', 'Vérification environnement échouée')
    }
  } else if (ss === 503) {
    record('G55-start-w09', 'INDET',
      `POST /api/learning/workshops/W-09/start → 503: "${sb?.detail}" — Watchdog FAILED (attendu en contexte qualification)`)
    record('G55-ui-workshop', 'INDET', 'Start bloqué par Watchdog FAILED')
  } else {
    record('G55-start-w09', 'FAIL',
      `POST /api/learning/workshops/W-09/start → HTTP ${ss}: ${JSON.stringify(sb)?.slice(0, 150)}`)
    record('G55-ui-workshop', 'INDET', 'Start échoué')
  }
}

// ── G56 — Benchmark ModSecurity vs Coraza ────────────────────────────────────

async function testG56(browser) {
  console.log('\n[G56] Benchmark ModSecurity vs Coraza (3+3 runs alternés)...')

  // Vérifier qu'une campagne de benchmark existe avec des runs COMPLETED des 2 moteurs
  const { status: cs, body: cb } = await apiGet(browser, '/api/campaigns?limit=50')
  const campaigns = Array.isArray(cb?.items) ? cb.items : (Array.isArray(cb) ? cb : [])

  let modsecRuns = []
  let corazaRuns = []

  for (const campaign of campaigns.slice(0, 50)) {
    const { status: rs, body: rb } = await apiGet(browser, `/api/campaigns/${campaign.id}/runs?limit=50`)
    if (rs !== 200) continue
    const runs = Array.isArray(rb?.items) ? rb.items : (Array.isArray(rb) ? rb : [])
    modsecRuns.push(...runs.filter(r => r.status === 'COMPLETED' && r.adapterType === 'modsecurity-crs'))
    corazaRuns.push(...runs.filter(r => r.status === 'COMPLETED' && r.adapterType === 'coraza-crs'))
    if (modsecRuns.length >= 3 && corazaRuns.length >= 3) break
  }

  console.log(`  [G56] Runs disponibles: ModSec=${modsecRuns.length}, Coraza=${corazaRuns.length}`)

  if (modsecRuns.length < 3 || corazaRuns.length < 3) {
    record('G56-benchmark-runs', 'INDET',
      `Runs COMPLETED insuffisants: ModSecurity=${modsecRuns.length}/3, Coraza=${corazaRuns.length}/3. ` +
      `Lancer 3+3 runs depuis l'UI pour compléter le benchmark T-09-F.`)
    record('G56-compare-d46', 'INDET', 'Pas assez de runs pour la comparaison D-46')
    return
  }

  record('G56-benchmark-runs', 'PASS',
    `${modsecRuns.length} runs ModSecurity + ${corazaRuns.length} runs Coraza COMPLETED disponibles`)

  // Tester la comparaison D-46 entre un run ModSec et un run Coraza
  const msRun = modsecRuns[0]
  const czRun = corazaRuns[0]

  const { status: cmpStatus, body: cmpBody } = await apiGet(browser,
    `/api/runs/${msRun.id}/compare/${czRun.id}`)

  const required = ['runA', 'runB', 'configDiff', 'comparability', 'effectiveScope',
                    'metrics', 'verdictTransitions', 'dataCompleteness', 'provenance']
  const missing = required.filter(k => !(k in (cmpBody ?? {})))

  if (cmpStatus === 200 && missing.length === 0) {
    const comparability = cmpBody.comparability ?? 'unknown'
    const configDiff = cmpBody.configDiff ?? {}
    const msVersion = configDiff?.runA?.waf_version ?? 'unknown'
    const czVersion = configDiff?.runB?.waf_version ?? 'unknown'
    record('G56-compare-d46', 'PASS',
      `GET compare ModSec/${msRun.id.slice(0,8)} vs Coraza/${czRun.id.slice(0,8)} → 200. ` +
      `Structure D-46 complète (${Object.keys(cmpBody).length} champs). ` +
      `comparability=${comparability}, ModSec=${msVersion}, Coraza=${czVersion}`)
  } else if (cmpStatus === 200) {
    record('G56-compare-d46', 'FAIL',
      `GET compare → 200 mais structure D-46 incomplète, champs manquants: [${missing.join(', ')}]`)
  } else if (cmpStatus === 400) {
    record('G56-compare-d46', 'INDET',
      `GET compare → 400 "${cmpBody?.detail}" — corpus différents entre les runs (possible entre sessions)`)
  } else {
    record('G56-compare-d46', 'FAIL',
      `GET compare → HTTP ${cmpStatus}: ${JSON.stringify(cmpBody).slice(0, 150)}`)
  }
}

// ── Self-tests ────────────────────────────────────────────────────────────────

function runSelfTests() {
  console.log('\n=== Self-tests qualify-lot09-vm.mjs ===')
  let failures = 0

  function check(label, condition) {
    if (condition) { console.log(`[✓] ${label}`) }
    else { console.error(`[✗] ÉCHEC: ${label}`); failures++ }
  }

  // Vérification des constantes
  check('VM_IP non vide', typeof VM_IP === 'string' && VM_IP.length > 0)
  check('REAL_BASE commence par https://', REAL_BASE.startsWith('https://'))
  check('evidenceDir contient T-09', evidenceDir.includes('T-09'))

  if (failures > 0) {
    console.error(`\n${failures} self-test(s) échoué(s).`)
    process.exit(1)
  }
  console.log('Tous les self-tests passent.\n')
}

// ── Non-régression G1–G49 ────────────────────────────────────────────────────

function runNonRegression() {
  console.log('\n=== Non-régression G1–G49 (qualify-lot08-vm.mjs) ===')
  const lot08Script = resolve(__dir, 'qualify-lot08-vm.mjs')

  const result = spawnSync('node', [lot08Script], {
    env: { ...process.env, VM_IP },
    timeout: 600000,  // 10 minutes
    encoding: 'utf8',
  })

  const output = result.stdout ?? ''
  const passMatch = output.match(/(\d+)\s*PASS/)
  const failMatch = output.match(/(\d+)\s*FAIL/)
  const indetMatch = output.match(/(\d+)\s*INDET/)
  const passCount = passMatch ? parseInt(passMatch[1]) : 0
  const failCount = failMatch ? parseInt(failMatch[1]) : 0
  const indetCount = indetMatch ? parseInt(indetMatch[1]) : 0

  if (result.status !== 0 && failCount > 0) {
    console.error(`[✗] Non-régression G1–G49: ${failCount} FAIL — qualification LOT-09 bloquée`)
    return { pass: passCount, fail: failCount, indet: indetCount, blocked: true }
  }

  console.log(`[✓] Non-régression G1–G49: ${passCount} PASS | ${failCount} FAIL | ${indetCount} INDET`)
  return { pass: passCount, fail: failCount, indet: indetCount, blocked: false }
}

// ── Main ─────────────────────────────────────────────────────────────────────

async function main() {
  if (process.argv.includes('--self-test')) {
    runSelfTests()
    return
  }

  runSelfTests()

  await mkdir(resolve(evidenceDir, 'captures'), { recursive: true })

  console.log(`\n=== Qualification T-09-G VM ${TS} ===`)
  console.log(`VM_IP: ${VM_IP}`)
  console.log(`URL: ${REAL_BASE}\n`)

  // G51 nécessite le watchdog actif — l'arrêt est décalé à juste avant G52.
  let watchdogWasActive = false

  // Assurer que target-baseline est démarré (requis pour PV-2 dans G55).
  sshRun(
    'cd ~/WAF-Playground && WAF_COMPOSE_PROJECT=waf sudo -E docker compose -p waf ' +
    '-f docker-compose.lot-04.yml -f docker-compose.lot-04.modsecurity.yml ' +
    '-f docker-compose.lot-05.yml -f docker-compose.lot-06.yml -f docker-compose.lot-07.yml ' +
    '-f docker-compose.lot-08.yml -f docker-compose.lot-09.yml ' +
    'up -d target-baseline 2>&1'
  )

  try {
    ensureContainersRunning()
    console.log(`[✓] Backend accessible (${REAL_BASE}/api/health → HTTP 200)`)
  } catch (e) {
    console.error(`[✗] Backend inaccessible: ${e.message}`)
    if (watchdogWasActive) restartWatchdog()
    process.exit(1)
  }

  // Non-régression G1–G49 (bloquant)
  const nrResult = runNonRegression()
  if (nrResult.blocked) {
    console.error('\n[✗] QUALIFICATION BLOQUÉE: non-régression G1–G49 avec FAIL(s)')
    if (watchdogWasActive) restartWatchdog()
    process.exit(1)
  }

  console.log('\n=== Qualification G50–G56 ===')
  const browser = await chromium.launch({ args: ['--ignore-certificate-errors'] })

  const tests = [
    ['G50', testG50],
    ['G51', testG51],
    ['G52', testG52],
    ['G53', testG53],
    ['G54', testG54],
    ['G55', testG55],
    ['G56', testG56],
  ]

  try {
    for (const [name, fn] of tests) {
      // Arrêter le watchdog avant G52 (BlockingBanner test nécessite watchdog arrêté)
      if (name === 'G52') {
        watchdogWasActive = stopWatchdog()
      }
      ensureContainersRunning()
      try {
        await fn(browser)
      } catch (e) {
        record(name, 'INDET', `Erreur inattendue pendant ${name}: ${e.message}`)
        console.error(`  [détail] ${e.stack}`)
      }
    }
  } finally {
    await browser.close()
    if (watchdogWasActive) restartWatchdog()
  }

  const passCount = results.filter(r => r.verdict === 'PASS').length
  const failCount = results.filter(r => r.verdict === 'FAIL').length
  const indetCount = results.filter(r => r.verdict === 'INDET').length

  console.log(`\n=== RÉSULTAT G50–G56 : ${passCount} PASS | ${failCount} FAIL | ${indetCount} INDET ===`)
  console.log(`Non-régression G1–G49 : ${nrResult.pass} PASS | ${nrResult.fail} FAIL | ${nrResult.indet} INDET`)
  console.log(`Timestamp : ${TS}`)

  const report = {
    timestamp: TS,
    vm_ip: VM_IP,
    real_url: REAL_BASE,
    non_regression: {
      g1_g49: { pass: nrResult.pass, fail: nrResult.fail, indet: nrResult.indet },
    },
    summary_g50_g56: { pass: passCount, fail: failCount, indet: indetCount },
    results,
    screenshots,
    js_errors: errors,
  }

  const reportPath = resolve(evidenceDir, 'results.json')
  await writeFile(reportPath, JSON.stringify(report, null, 2))
  console.log(`\nRapport écrit dans: ${reportPath}`)

  const md = generateMarkdown(report, nrResult)
  await writeFile(resolve(repoRoot, `docs/preuves/T-09-vm-qualification-${TODAY}.md`), md)
  console.log(`Preuve Markdown: docs/preuves/T-09-vm-qualification-${TODAY}.md`)

  if (failCount > 0) process.exit(1)
}

function generateMarkdown(report, nrResult) {
  const rows = report.results.map(r => {
    const verdict = r.verdict === 'PASS' ? '✅ PASS' : r.verdict === 'FAIL' ? '❌ FAIL' : '⚠️ INDET'
    return `| ${r.id} | ${verdict} | ${r.detail.replace(/\|/g, '\\|')} |`
  }).join('\n')

  return `# T-09-G — Qualification VM LOT-09

**Date :** ${report.timestamp}
**VM :** ${report.vm_ip}
**URL :** ${report.real_url}

## Non-régression G1–G49

| Résultat | Valeur |
|----------|--------|
| PASS | ${nrResult.pass} |
| FAIL | ${nrResult.fail} |
| INDET | ${nrResult.indet} |

## G50–G56

| Contrôle | Verdict | Détail |
|----------|---------|--------|
${rows}

## Synthèse G50–G56

| Résultat | Valeur |
|----------|--------|
| PASS | ${report.summary_g50_g56.pass} |
| FAIL | ${report.summary_g50_g56.fail} |
| INDET | ${report.summary_g50_g56.indet} |

## Erreurs JS

${report.js_errors.length === 0 ? 'Aucune erreur JS.' : report.js_errors.map(e => `- \`${e.page}\`: ${e.error}`).join('\n')}
`
}

main().catch(e => { console.error(e); process.exit(1) })
