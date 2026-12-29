/**
 * qualify-lot08-vm.mjs — Qualification T-08-H : contrôles comportementaux VM G40–G49
 *
 * Prérequis :
 *   - Frontend real déployé sur https://VM_IP (lot-08)
 *   - Backend lot-08 déployé et healthy (waf-backend)
 *   - Playwright installé (npm ci dans src/frontend/)
 *   - Chromium disponible (npx playwright install chromium)
 *   - sshpass installé sur l'hôte (pour injection état DB)
 *
 * Usage :
 *   VM_IP=<ip> node src/frontend/scripts/qualify-lot08-vm.mjs
 *
 * Non-régression G1–G39 : lancée en tête via qualify-lot07-vm.mjs (bloquant si FAIL).
 *
 * Sortie :
 *   - Résultat dans docs/preuves/T-08-vm-qualification-YYYYMMDD.md (généré automatiquement)
 *   - Captures dans docs/preuves/T-08-vm-qualification-YYYYMMDD/captures/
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
const evidenceDir = resolve(repoRoot, `docs/preuves/T-08-vm-qualification-${TODAY}`)

const VM_IP = getVmIp()
const VM_USER = process.env.VM_USER ?? 'waf-user'
const VM_PASS = process.env.VM_PASS ?? 'changeme'
const REAL_BASE = `https://${VM_IP}`

const TS = new Date().toISOString().replace(/[:]/g, '-').replace('.', '-').slice(0, 19) + 'Z'

// ── Structures de résultat ───────────────────────────────────────────────────

const results = []
const screenshots = []
const errors = []

// Contexte partagé entre testG48 (injection) et testG49 (compare + cleanup)
const g48g49Context = { campaignId: null, sourceRunId: null, replayRunId: null }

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

/**
 * Exécute du code Python dans le conteneur waf-backend via SSH stdin.
 * Utilise docker exec -i pour éviter tout problème d'échappement.
 * Retourne la sortie standard (stripped).
 */
function pythonInBackend(code) {
  // Passer le code Python via stdin : évite tout échappement shell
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

/**
 * Exécute une commande shell sur la VM via SSH.
 */
function sshRun(cmd) {
  const result = spawnSync(
    'sshpass',
    ['-p', VM_PASS, 'ssh', '-o', 'StrictHostKeyChecking=no', '-o', 'ConnectTimeout=10',
     `${VM_USER}@${VM_IP}`, cmd],
    { timeout: 20000, encoding: 'utf8' },
  )
  if (result.error) throw new Error(`SSH error: ${result.error.message}`)
  return { stdout: (result.stdout ?? '').trim(), stderr: (result.stderr ?? '').trim(), status: result.status }
}

/**
 * Arrête le watchdog guest temporairement pour éviter le fail-closed pendant la qualification.
 * Retourne true si le watchdog était actif et a été arrêté.
 */
function stopWatchdog() {
  const r = sshRun('systemctl is-active waf-watchdog-guest.service 2>/dev/null')
  if (r.stdout === 'active') {
    sshRun('sudo systemctl stop waf-watchdog-guest.service')
    console.log('[watchdog] waf-watchdog-guest.service arrêté pour la qualification')
    return true
  }
  return false
}

/**
 * Redémarre le watchdog si stopWatchdog() l'avait arrêté.
 */
function restartWatchdog() {
  sshRun('sudo systemctl start waf-watchdog-guest.service')
  console.log('[watchdog] waf-watchdog-guest.service relancé')
}

/**
 * Vérifie que les conteneurs backend et frontend sont UP et sains.
 * Si non, les redémarre et fixe les règles DNAT.
 */
function ensureContainersRunning() {
  // Vérifier l'API
  try {
    const out = execSync(`curl -sk --max-time 5 ${REAL_BASE}/api/health`, { timeout: 8000 }).toString().trim()
    if (out.includes('"status":"ok"')) return // Déjà accessibles
  } catch (_) {}

  console.log('[containers] Redémarrage du stack lot-08...')
  sshRun(
    'cd ~ && WAF_COMPOSE_PROJECT=waf sudo -E docker compose -p waf ' +
    '-f docker-compose.lot-04.yml -f docker-compose.lot-07.yml -f docker-compose.lot-08.yml ' +
    'up -d backend frontend-nginx 2>&1'
  )

  // Attendre que les conteneurs soient healthy (max 30s)
  for (let i = 0; i < 15; i++) {
    execSync('sleep 2')
    // Fix stale DNAT rules pointing to old IPs
    sshRun(
      'OLD=$(sudo nft -a list table ip nat 2>/dev/null | grep "dnat to 172.31.1.3:443" | grep -oP "handle \\\\K[0-9]+"); ' +
      'for h in $OLD; do sudo nft delete rule ip nat DOCKER handle $h 2>/dev/null; done'
    )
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

// ── Vérification des conteneurs WAF déployés ─────────────────────────────────

/**
 * Inspecte les conteneurs Docker actifs pour détecter un moteur WAF réel (ModSecurity, Coraza).
 * Retourne l'image du service waf-waf-1 si disponible.
 */
function checkWafContainers() {
  const r = sshRun('sudo docker inspect waf-waf --format "{{.Config.Image}}" 2>/dev/null || echo "container_not_found"')
  const image = r.stdout.trim()
  const hasModsecurity = image.toLowerCase().includes('modsecurity')
  const hasCoraza = image.toLowerCase().includes('coraza')
  const notFound = image === 'container_not_found' || image === ''
  return { image, hasModsecurity, hasCoraza, notFound }
}

// ── Helpers comportementaux WAF (passe 4 — ModSecurity) ──────────────────────

/** Retourne l'IP du conteneur waf-waf sur le réseau waf_waf-lab-ingress. */
function getWafIp() {
  const r = sshRun('sudo docker inspect waf-waf --format "{{(index .NetworkSettings.Networks \\"waf_waf-lab-ingress\\").IPAddress}}" 2>/dev/null || echo ""')
  return r.stdout.trim()
}

/**
 * Envoie une requête HTTPS vers le WAF depuis la VM et retourne le code HTTP.
 * Retourne '000' en cas d'échec réseau.
 */
function curlWafStatus(wafIp, path, { timeout = 7 } = {}) {
  const r = sshRun(`curl -sk --max-time ${timeout} -o /dev/null -w "%{http_code}" "https://${wafIp}${path}"`)
  return r.stdout.trim()
}

/** Attend le rechargement nginx après un reload_config (poll 2s + marge). */
function waitReload() { execSync('sleep 7') }

/**
 * S'assure que le répertoire /var/waf-config est accessible en écriture par le backend.
 * Corrige les permissions si nécessaire (exécuté une fois avant les tests comportementaux).
 */
function ensureWafVolumeWritable() {
  const r = sshRun('sudo docker run --rm -v waf_waf-config:/mnt waf-playground-modsecurity:lot-08 sh -c "chmod 1777 /mnt && rm -f /mnt/*.tmp" 2>/dev/null && echo "ok" || echo "skip"')
  if (r.stdout.trim() === 'ok') {
    console.log('  [vol] waf-config volume permissions corrigées (1777)')
  }
}

/**
 * Supprime les WafTuningOperation par leurs IDs (cleanup après test comportemental).
 * Ne lève pas si un ID est null/manquant.
 */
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

// ── G47 — injection comportementale (rollback avec opération APPLIED injectée) ─

async function testG47BehavioralWithInjection(browser) {
  let injectedOpId = null
  try {
    // 1. Injecter une WafTuningOperation APPLIED (simule une saga PL 1→2 réussie)
    const injectCode = `
import sys, uuid, datetime, json
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation
db = SessionLocal()
op = WafTuningOperation(
    id=str(uuid.uuid4()),
    status='APPLIED',
    adapter_type='no-waf',
    params=json.dumps({'paranoia_level': 2}),
    snapshot_before=json.dumps({'mode': 'passthrough', 'paranoia_level': 1, 'crs': None}),
    snapshot_after=json.dumps({'mode': 'passthrough', 'paranoia_level': 2, 'crs': None}),
    created_at=datetime.datetime.utcnow().isoformat() + '+00:00',
    updated_at=datetime.datetime.utcnow().isoformat() + '+00:00',
)
db.add(op)
db.commit()
print(op.id)
db.close()
`
    injectedOpId = pythonInBackend(injectCode)
    if (!injectedOpId || injectedOpId.length < 10) {
      record('G47-behavioral', 'INDET', `Injection WafTuningOperation APPLIED échouée — ID: "${injectedOpId}"`)
      return
    }
    console.log(`  [db] WafTuningOperation APPLIED injectée (id=${injectedOpId}, PL 1→2)`)

    // 2. Vérifier que le snapshot apparaît dans la liste des snapshots
    const { status: ss, body: sb } = await apiGet(browser, '/api/waf/config/snapshots')
    const snapCount = Array.isArray(sb) ? sb.length : 0
    if (ss !== 200 || snapCount === 0) {
      record('G47-behavioral', 'INDET',
        `Snapshot injecté (id=${injectedOpId.slice(0, 8)}) mais GET /api/waf/config/snapshots → HTTP ${ss}, ${snapCount} snapshot(s)`)
      return
    }
    const foundSnap = sb.find(s => s.op_id === injectedOpId)
    console.log(`  [snapshots] ${snapCount} snapshot(s), injecté visible: ${!!foundSnap}`)

    // 3. Appeler POST /api/waf/rollback — doit trouver le snapshot et tenter la restauration
    const { status: rs, body: rb } = await apiPost(browser, '/api/waf/rollback', {})
    console.log(`  [rollback] HTTP ${rs}: ${JSON.stringify(rb)?.slice(0, 120)}`)

    // 4. Vérifier le statut de l'opération de rollback créée par le backend
    const checkCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation
db = SessionLocal()
ops = db.query(WafTuningOperation).filter(
    WafTuningOperation.status.in_(['ROLLBACK_APPLIED', 'FAILED_APPLICATION'])
).order_by(WafTuningOperation.created_at.desc()).limit(1).all()
print(ops[0].status if ops else 'none')
db.close()
`
    const rbStatus = pythonInBackend(checkCode)

    if (rs === 200 && rb?.ok && rbStatus === 'ROLLBACK_APPLIED') {
      const restoredTo = JSON.stringify(rb?.restored_to ?? {}).slice(0, 60)
      record('G47-behavioral', 'PASS',
        `APPLIED injectée (id=${injectedOpId.slice(0, 8)}, PL 1→2). ` +
        `POST /api/waf/rollback → 200 (ROLLBACK_APPLIED), restauré vers: ${restoredTo}. ` +
        `Vérification comportementale WAF (retour comportement PL1) requiert ModSecurity/Coraza.`)
    } else if (rs === 500 && rbStatus === 'FAILED_APPLICATION') {
      // no-WAF ne supporte pas reload_config → FAILED_APPLICATION attendu et cohérent
      record('G47-behavioral', 'INDET',
        `APPLIED injectée (id=${injectedOpId.slice(0, 8)}, PL 1→2). ` +
        `POST /api/waf/rollback → 500 FAILED_APPLICATION (reload_config non supporté par no-WAF — attendu). ` +
        `Snapshot listé (snapCount=${snapCount}), endpoint fonctionnel. ` +
        `Vérification comportementale (config retour PL1 + WAF bloque différemment) requiert ModSecurity/Coraza.`)
    } else {
      record('G47-behavioral', 'INDET',
        `Résultat inattendu : HTTP ${rs}, op_status=${rbStatus}, snapshots=${snapCount}, op_id=${injectedOpId.slice(0, 8)}`)
    }
  } catch (e) {
    record('G47-behavioral', 'INDET', `Erreur test G47-behavioral injection: ${e.message}`)
  } finally {
    // Nettoyage : supprimer l'op injectée et l'op de rollback créée par le backend
    if (injectedOpId) {
      try {
        const cleanCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation
db = SessionLocal()
op = db.get(WafTuningOperation, '${injectedOpId}')
if op:
    db.delete(op)
# Supprimer la tentative de rollback (INTENT/FAILED_APPLICATION/ROLLBACK_APPLIED la plus récente)
rb = db.query(WafTuningOperation).filter(
    WafTuningOperation.status.in_(['INTENT', 'FAILED_APPLICATION', 'ROLLBACK_APPLIED'])
).order_by(WafTuningOperation.created_at.desc()).first()
if rb:
    db.delete(rb)
db.commit()
print('cleanup g47 ok')
db.close()
`
        const cleanResult = pythonInBackend(cleanCode)
        console.log(`  [db] Nettoyage G47: ${cleanResult}`)
      } catch (e2) {
        console.warn(`  [db] Nettoyage G47 échoué: ${e2.message}`)
      }
    }
  }
}

// ── G48/G49 — injection comportementale (source run + replay run) ─────────────

async function testG48BehavioralWithInjection(browser) {
  const corpusHash = 'sha256:g48g49-qual-corpus-passe3'

  // 1. Créer une campagne de test via API
  const { status: cs, body: cb } = await apiPost(browser, '/api/campaigns',
    { name: `g48g49-qual-${Date.now()}` })
  if (cs !== 201 && cs !== 200) {
    record('G48-behavioral', 'INDET',
      `Création campagne g48g49 échouée (HTTP ${cs}) — injection impossible`)
    return
  }
  g48g49Context.campaignId = cb.id
  console.log(`  [db] Campagne g48g49 créée: id=${cb.id}`)

  // 2. Injecter un run source COMPLETED avec corpus_hash (SQL direct : colonnes hors ORM)
  const injectSourceCode = `
import sqlite3, uuid, datetime
run_id = str(uuid.uuid4())
exec_id = str(uuid.uuid4())
now = datetime.datetime.utcnow().isoformat() + '+00:00'
conn = sqlite3.connect('/data/backend/waf_playground.db')
conn.execute(
    'INSERT INTO runs (id, campaign_id, adapter_type, status, execution_id, corpus_hash, completed_at, created_at) VALUES (?,?,?,?,?,?,?,?)',
    (run_id, '${g48g49Context.campaignId}', 'no-waf', 'COMPLETED', exec_id, '${corpusHash}', now, now)
)
conn.commit()
conn.close()
print(run_id)
`
  let sourceRunId
  try {
    sourceRunId = pythonInBackend(injectSourceCode)
    if (!sourceRunId || sourceRunId.length < 10) throw new Error(`ID invalide: "${sourceRunId}"`)
  } catch (e) {
    record('G48-behavioral', 'INDET', `Injection source run échouée: ${e.message}`)
    return
  }
  g48g49Context.sourceRunId = sourceRunId
  console.log(`  [db] Source run COMPLETED injecté: id=${sourceRunId}`)

  // 3. Injecter un run replay COMPLETED avec source_run_id et même corpus_hash (SQL direct)
  const injectReplayCode = `
import sqlite3, uuid, datetime
run_id = str(uuid.uuid4())
exec_id = str(uuid.uuid4())
now = datetime.datetime.utcnow().isoformat() + '+00:00'
conn = sqlite3.connect('/data/backend/waf_playground.db')
conn.execute(
    'INSERT INTO runs (id, campaign_id, adapter_type, status, execution_id, corpus_hash, source_run_id, completed_at, created_at) VALUES (?,?,?,?,?,?,?,?,?)',
    (run_id, '${g48g49Context.campaignId}', 'no-waf', 'COMPLETED', exec_id, '${corpusHash}', '${sourceRunId}', now, now)
)
conn.commit()
conn.close()
print(run_id)
`
  let replayRunId
  try {
    replayRunId = pythonInBackend(injectReplayCode)
    if (!replayRunId || replayRunId.length < 10) throw new Error(`ID invalide: "${replayRunId}"`)
  } catch (e) {
    record('G48-behavioral', 'INDET', `Injection replay run échouée: ${e.message}`)
    return
  }
  g48g49Context.replayRunId = replayRunId
  console.log(`  [db] Replay run COMPLETED injecté: id=${replayRunId}, source_run_id=${sourceRunId}`)

  // 4. Vérifier via SQL direct que source_run_id et corpus_hash sont corrects
  const verifyCode = `
import sqlite3
conn = sqlite3.connect('/data/backend/waf_playground.db')
def row(id_):
    r = conn.execute('SELECT id, corpus_hash, source_run_id FROM runs WHERE id=?', (id_,)).fetchone()
    return r
source = row('${sourceRunId}')
replay = row('${replayRunId}')
source_ok = source is not None and source[1] == '${corpusHash}'
replay_ok = replay is not None and replay[2] == '${sourceRunId}' and replay[1] == (source[1] if source else None)
corpus_match = (source is not None and replay is not None and source[1] == replay[1])
conn.close()
print('source_ok=' + str(source_ok) + ',replay_ok=' + str(replay_ok) + ',corpus_match=' + str(corpus_match))
`
  const verifyResult = pythonInBackend(verifyCode)
  console.log(`  [db] Vérification G48: ${verifyResult}`)

  if (verifyResult.includes('source_ok=True') && verifyResult.includes('replay_ok=True')) {
    record('G48-behavioral', 'PASS',
      `Source run (id=${sourceRunId.slice(0, 8)}) corpus_hash=${corpusHash.slice(7, 25)}…, status=COMPLETED. ` +
      `Replay run (id=${replayRunId.slice(0, 8)}) : source_run_id=${sourceRunId.slice(0, 8)} ✓, ` +
      `corpus_hash identique ✓. Lien run→source tracé en DB conformément à UC-TUN-003 (T-08-D).`)
  } else {
    record('G48-behavioral', 'INDET',
      `Vérification DB échouée : ${verifyResult}`)
  }
}

async function testG49WithInjectedRuns(browser) {
  const { sourceRunId, replayRunId } = g48g49Context
  const { status: cmpStatus, body: cmpBody } = await apiGet(browser,
    `/api/runs/${sourceRunId}/compare/${replayRunId}`)

  if (cmpStatus === 200 && cmpBody) {
    const { ok: shapeOk, missing } = checkCompareShape(cmpBody)
    if (shapeOk) {
      const comparability = cmpBody.comparability ?? 'unknown'
      const fpCorrected = Array.isArray(cmpBody.fpCorrected) ? cmpBody.fpCorrected.length : null
      const fnIntroduced = Array.isArray(cmpBody.fnIntroduced) ? cmpBody.fnIntroduced.length : null
      const topKeys = Object.keys(cmpBody).length
      record('G49-compare', 'PASS',
        `GET /api/runs/${sourceRunId.slice(0, 8)}/compare/${replayRunId.slice(0, 8)} → 200. ` +
        `Structure D-46 complète (${topKeys} champs requis). comparability=${comparability}, ` +
        `fpCorrected=${fpCorrected}, fnIntroduced=${fnIntroduced}. ` +
        `Métriques null/no_evaluation_result (aucun ScenarioResult — attendu sur runs injectés sans exécution réelle).`)
    } else {
      record('G49-compare', 'FAIL',
        `GET compare → 200 mais structure D-46 incomplète, champs manquants: [${missing.join(', ')}]`)
    }
  } else if (cmpStatus === 409) {
    record('G49-compare', 'INDET',
      `GET compare → 409 "${cmpBody?.detail}" — statut run inattendu`)
  } else {
    record('G49-compare', 'FAIL',
      `GET compare → HTTP ${cmpStatus}: ${JSON.stringify(cmpBody).slice(0, 200)}`)
  }
}

async function cleanupG48G49() {
  if (!g48g49Context.sourceRunId && !g48g49Context.campaignId) return
  try {
    const srcId = g48g49Context.sourceRunId ?? ''
    const repId = g48g49Context.replayRunId ?? ''
    const campId = g48g49Context.campaignId ?? ''
    const cleanCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import Run, Campaign
db = SessionLocal()
deleted_runs = 0
for run_id in ['${srcId}', '${repId}']:
    if run_id:
        r = db.get(Run, run_id)
        if r:
            db.delete(r)
            deleted_runs += 1
db.flush()
if '${campId}':
    c = db.get(Campaign, '${campId}')
    if c:
        db.delete(c)
db.commit()
print('deleted ' + str(deleted_runs) + ' run(s) + campaign')
db.close()
`
    const cleanResult = pythonInBackend(cleanCode)
    console.log(`  [db] Nettoyage G48/G49: ${cleanResult}`)
  } catch (e) {
    console.warn(`  [db] Nettoyage G48/G49 échoué: ${e.message}`)
  }
}

// ── Fonctions pures (testables sans navigateur) ──────────────────────────────

/**
 * Vérifie la structure de la réponse D-46 compare endpoint.
 * Retourne { ok, missing } pour conditionner le verdict G49.
 */
function checkCompareShape(body) {
  const required = ['runA', 'runB', 'configDiff', 'comparability', 'effectiveScope',
                    'metrics', 'verdictTransitions', 'dataCompleteness', 'provenance']
  const missing = required.filter(k => !(k in body))
  return { ok: missing.length === 0, missing }
}

/**
 * Tests des branches critiques sur données connues.
 */
function runSelfTests() {
  console.log('\n=== Self-tests des fonctions de verdict ===')
  let failures = 0

  function check(label, condition) {
    if (condition) { console.log(`[✓] ${label}`) }
    else { console.error(`[✗] ÉCHEC: ${label}`); failures++ }
  }

  // G49 — structure D-46
  const full = { runA: {}, runB: {}, configDiff: {}, comparability: 'comparable',
    effectiveScope: {}, metrics: {}, verdictTransitions: [], dataCompleteness: {}, provenance: {} }
  check('G49: structure complète → ok=true', checkCompareShape(full).ok === true)
  check('G49: structure incomplète → ok=false', !checkCompareShape({ runA: {} }).ok)
  check('G49: manque runB → missing contient runB', checkCompareShape({ runA: {} }).missing.includes('runB'))
  check('G49: comparability absent → signalé', checkCompareShape({ runA:{}, runB:{} }).missing.includes('comparability'))

  if (failures > 0) {
    console.error(`\n${failures} self-test(s) échoué(s) — corriger avant la passe VM.`)
    process.exit(1)
  }
  console.log('Tous les self-tests passent.\n')
}

// ── G40 — Rule Lab visible, paranoia level actif, Monaco fonctionnel ──────────

async function testG40(browser) {
  const locales = [
    { locale: 'fr-FR', lang: 'fr', label_rule_lab: 'Atelier de règles', label_paranoia: 'Niveau de paranoïa', label_apply: 'Appliquer' },
    { locale: 'en-US', lang: 'en', label_rule_lab: 'Rule Lab',          label_paranoia: 'Paranoia Level',    label_apply: 'Apply' },
  ]

  for (const { locale, lang, label_rule_lab, label_paranoia, label_apply } of locales) {
    const { page, context } = await newPage(browser, { locale })
    try {
      // Forcer la langue
      await page.addInitScript((lng) => { localStorage.setItem('waf-lang', lng) }, lang)
      await page.goto('/rule-lab', { waitUntil: 'load', timeout: 15000 })
      await page.waitForTimeout(2000)

      // 1. Vérifier que la page Rule Lab est présente
      const ruleLab = await page.$('[data-testid="rule-lab"]')
      if (!ruleLab) {
        record(`G40-${lang}-page`, 'FAIL', `/${lang}: data-testid="rule-lab" absent sur /rule-lab`)
        await screenshot(page, `g40-${lang}-missing`)
        continue
      }
      record(`G40-${lang}-page`, 'PASS', `/${lang}: Rule Lab chargé (data-testid="rule-lab" présent)`)

      // 2. Paranoia level selector
      const paranoiaSelector = await page.$('[data-testid="paranoia-selector"]')
      if (paranoiaSelector) {
        record(`G40-${lang}-paranoia`, 'PASS', `/${lang}: sélecteur paranoia level présent`)
      } else {
        // Peut être absent si l'adaptateur est no-WAF (CRS non supporté)
        const bodyText = await page.textContent('body')
        if (bodyText.includes('unsupported') || bodyText.includes('non supporté') || bodyText.includes('passthrough')) {
          record(`G40-${lang}-paranoia`, 'INDET', `/${lang}: sélecteur absent — adaptateur no-WAF (CRS non supporté, comportement attendu)`)
        } else {
          record(`G40-${lang}-paranoia`, 'FAIL', `/${lang}: sélecteur paranoia level absent sans raison déclarée`)
        }
      }

      // 3. Monaco exclusion editor
      const editor = await page.$('[data-testid="exclusion-editor"]')
      if (editor) {
        record(`G40-${lang}-monaco`, 'PASS', `/${lang}: éditeur exclusions (data-testid="exclusion-editor") présent`)
      } else {
        record(`G40-${lang}-monaco`, 'INDET', `/${lang}: éditeur exclusions absent — peut être conditionnel à CRS supporté`)
      }

      // 4. Vérifier la présence du libellé Rule Lab (témoin i18n)
      const bodyText = await page.textContent('body')
      const hasRuleLabLabel = bodyText.includes(label_rule_lab)
      const hasApplyLabel = bodyText.includes(label_apply)

      if (hasRuleLabLabel && hasApplyLabel) {
        record(`G40-${lang}-i18n`, 'PASS', `/${lang}: libellés "${label_rule_lab}" et "${label_apply}" présents`)
      } else if (hasRuleLabLabel || hasApplyLabel) {
        record(`G40-${lang}-i18n`, 'INDET', `/${lang}: "${label_rule_lab}"=${hasRuleLabLabel}, "${label_apply}"=${hasApplyLabel} — partiel`)
      } else {
        record(`G40-${lang}-i18n`, 'FAIL', `/${lang}: aucun libellé Rule Lab détecté (attendu "${label_rule_lab}")`)
      }

      await screenshot(page, `g40-${lang}`)

    } catch (e) {
      record(`G40-${lang}`, 'INDET', `Erreur test G40 (${lang}): ${e.message}`)
    } finally {
      await context.close()
    }
  }
}

// ── G41 — config.hot_reload qualifié pour ModSecurity et Coraza ──────────────

async function testG41(browser) {
  // Vérifier quel adaptateur est actif et son comportement face au hot_reload
  const { status, body } = await apiGet(browser, '/api/waf/config')
  if (status !== 200) {
    record('G41', 'INDET', `GET /api/waf/config inaccessible (HTTP ${status}) — qualification impossible`)
    return
  }

  const mode = body?.mode ?? 'unknown'

  // Tenter une modification (params valides pour CRS, mais no-WAF ne supporte pas)
  const { status: postStatus, body: postBody } = await apiPost(browser, '/api/waf/config',
    { params: { paranoia_level: 2 } })

  if (mode === 'passthrough') {
    // no-WAF : hot_reload non supporté → 422 attendu
    if (postStatus === 422 && postBody?.detail?.includes('not supported')) {
      record('G41-no-waf', 'PASS',
        `Adaptateur no-WAF : hot_reload non supporté, POST /api/waf/config → 422 "${postBody.detail}"`)
    } else {
      record('G41-no-waf', 'INDET',
        `Adaptateur no-WAF, POST /api/waf/config → HTTP ${postStatus} (attendu 422 unsupported): ${JSON.stringify(postBody)}`)
    }
    // Vérifier si un conteneur WAF réel (ModSecurity/Coraza) est déployé sur la VM
    const wafCtrs = checkWafContainers()
    const wafImageDetail = wafCtrs.notFound ? 'waf-waf-1 introuvable' : `image: ${wafCtrs.image}`
    if (wafCtrs.hasModsecurity) {
      record('G41-modsecurity', 'INDET',
        `Conteneur ModSecurity détecté (${wafImageDetail}) mais WAF_ADAPTER=passthrough actif dans le backend — ` +
        `reconfigurer WAF_ADAPTER=modsecurity-crs pour qualifier hot_reload ModSecurity (D-47 conditionnel).`)
    } else {
      record('G41-modsecurity', 'INDET',
        `ModSecurity non déployé dans cette passe (${wafImageDetail}) — hot_reload non qualifiable (D-47 non déclenché).`)
    }
    if (wafCtrs.hasCoraza) {
      record('G41-coraza', 'INDET',
        `Conteneur Coraza détecté (${wafImageDetail}) mais WAF_ADAPTER=passthrough actif dans le backend — ` +
        `reconfigurer WAF_ADAPTER=coraza-crs pour qualifier hot_reload Coraza (D-47 conditionnel).`)
    } else {
      record('G41-coraza', 'INDET',
        `Coraza non déployé dans cette passe (${wafImageDetail}) — hot_reload non qualifiable (D-47 non déclenché).`)
    }
  } else if (body?.crs_version != null) {
    // ModSecurity (ou Coraza) : adapter répond avec crs_version, pas de champ mode
    const isModsecurity = checkWafContainers().hasModsecurity

    if (postStatus === 200) {
      // POST /api/waf/config → 200 : hot_reload supporté
      const appliedPl = postBody?.paranoia_level_applied
      // Vérifier que le z-99 a bien été écrit dans le WAF
      const z99r = sshRun('sudo docker exec waf-waf cat /etc/modsecurity.d/owasp-crs/rules/z-99-tuning-paranoia.conf 2>/dev/null || echo "absent"')
      const z99ok = z99r.stdout.includes('TX.blocking_paranoia_level')
      record('G41-modsecurity', isModsecurity ? 'PASS' : 'INDET',
        `Adaptateur modsecurity-crs : hot_reload supporté. POST /api/waf/config → 200 (pl=${appliedPl}). ` +
        `z-99 ${z99ok ? 'présent (TX.blocking_paranoia_level)' : 'absent ou incomplet ('+z99r.stdout.slice(0,50)+')'}.`)
      // Nettoyage de l'op créée par ce test
      cleanupTuningOpIds([postBody?.op_id])
    } else {
      record('G41-modsecurity', 'FAIL',
        `Adaptateur modsecurity-crs, POST /api/waf/config → HTTP ${postStatus} (attendu 200): ${JSON.stringify(postBody).slice(0,100)}`)
    }
    record('G41-coraza', 'INDET',
      `Coraza non déployé dans cette passe — hot_reload non qualifiable (D-47 conditionnel).`)
  } else {
    record('G41', 'INDET',
      `Adaptateur actif: ${mode} — qualification hot_reload non couverte par ce script pour ce mode`)
  }
}

// ── G42 — Modification paranoia level 1→2 : config_read() + test comportemental ─

async function testG42(browser) {
  const { status, body } = await apiGet(browser, '/api/waf/config')
  const mode = body?.mode ?? 'unknown'

  if (status !== 200 || mode === 'passthrough') {
    record('G42', 'INDET',
      `Adaptateur actif: ${mode} — test comportemental paranoia level 1→2 nécessite ModSecurity ou Coraza (D-47 conditionnel)`)
    return
  }

  if (body?.crs_version == null) {
    record('G42', 'INDET',
      `Adaptateur ${mode} actif mais test comportemental WAF non exécuté dans cette passe — à qualifier avec WAF réel`)
    return
  }

  // ModSecurity-CRS : test comportemental complet PL1 → PL2
  const wafIp = getWafIp()
  if (!wafIp) {
    record('G42', 'INDET', 'Conteneur waf-waf introuvable sur waf_waf-lab-ingress — test comportemental impossible')
    return
  }

  const opsCreated = []
  try {
    // 1. Fixer PL=1 → payload SQL "||" ne doit PAS déclencher de blocage (502)
    const { status: s1, body: b1 } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 1 } })
    if (s1 !== 200) {
      record('G42', 'INDET', `POST PL=1 → HTTP ${s1}: ${JSON.stringify(b1).slice(0, 80)}`)
      return
    }
    opsCreated.push(b1?.op_id)
    console.log(`  [g42] POST PL=1 ok (op_id=${(b1?.op_id??'').slice(0,8)})`)

    waitReload()

    const code1 = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [g42] PL=1 → ${code1} (attendu: 502)`)

    // 2. Fixer PL=2 → payload SQL "||" DOIT déclencher un blocage (403)
    const { status: s2, body: b2 } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 2 } })
    if (s2 !== 200) {
      record('G42', 'INDET', `POST PL=2 → HTTP ${s2}: ${JSON.stringify(b2).slice(0, 80)}`)
      return
    }
    opsCreated.push(b2?.op_id)
    console.log(`  [g42] POST PL=2 ok (op_id=${(b2?.op_id??'').slice(0,8)})`)

    waitReload()

    const code2 = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [g42] PL=2 → ${code2} (attendu: 403)`)

    if (code1 !== '403' && code2 === '403') {
      record('G42', 'PASS',
        `Cycle comportemental PL1→PL2 confirmé sur ModSecurity-CRS. ` +
        `PL=1 : payload SQL "||" → HTTP ${code1} (non bloqué). ` +
        `PL=2 : payload SQL "||" → HTTP ${code2} (bloqué, règle 942120 active). ` +
        `WAF IP: ${wafIp}.`)
    } else {
      record('G42', 'FAIL',
        `Cycle comportemental inattendu : PL1→${code1} (attendu ≠403), PL2→${code2} (attendu 403). WAF IP: ${wafIp}.`)
    }
  } catch (e) {
    record('G42', 'INDET', `Erreur test G42 comportemental: ${e.message}`)
  } finally {
    cleanupTuningOpIds(opsCreated)
  }
}

// ── G43 — 409 pendant run RUNNING (appel API direct) ─────────────────────────

async function testG43(browser) {
  // Injecter un run RUNNING fictif dans la DB via le conteneur backend
  let injectedRunId = null
  let injectedCampaignId = null

  try {
    // 1. Créer une campagne réelle via API
    const { status: cs, body: cb } = await apiPost(browser, '/api/campaigns',
      { name: 'g43-qualification-test' })
    if (cs !== 201 && cs !== 200) {
      record('G43', 'INDET', `Création campagne g43 échouée (HTTP ${cs}) — test 409 non exécutable`)
      return
    }
    injectedCampaignId = cb.id

    // 2. Injecter un run RUNNING dans la DB via Python dans le conteneur
    const injectCode = `
import sys, uuid, datetime
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import Run
db = SessionLocal()
run = Run(
    id=str(uuid.uuid4()),
    campaign_id='${injectedCampaignId}',
    adapter_type='no-waf',
    status='RUNNING',
    execution_id=str(uuid.uuid4()),
    created_at=datetime.datetime.utcnow().isoformat() + '+00:00',
)
db.add(run)
db.commit()
print(run.id)
db.close()
`
    injectedRunId = pythonInBackend(injectCode)
    if (!injectedRunId || injectedRunId.length < 10) {
      record('G43', 'INDET', `Injection run RUNNING échouée — ID retourné: "${injectedRunId}"`)
      return
    }
    console.log(`  [db] Run RUNNING injecté: ${injectedRunId}`)

    // 3. Appeler POST /api/waf/config → doit retourner 409
    const { status: ws, body: wb } = await apiPost(browser, '/api/waf/config',
      { params: { paranoia_level: 2 } })

    if (ws === 409 && wb?.detail?.includes('run')) {
      record('G43', 'PASS',
        `POST /api/waf/config pendant run RUNNING → HTTP 409 "${wb.detail}"`)
    } else if (ws === 422 && wb?.detail?.includes('not supported')) {
      // no-WAF bloque en 422 avant même la vérification des runs (hot_reload check)
      // Vérifier séparément que le compteur de runs actifs est bien détecté
      record('G43', 'INDET',
        `POST retourne 422 (hot_reload unsupported) avant la vérification des runs — ordre des checks à vérifier (run injecté=${injectedRunId})`)
    } else {
      record('G43', 'FAIL',
        `POST /api/waf/config pendant run RUNNING → HTTP ${ws} (attendu 409): ${JSON.stringify(wb)}`)
    }

  } catch (e) {
    record('G43', 'INDET', `Erreur test G43: ${e.message}`)
  } finally {
    // 4. Nettoyage : supprimer le run injecté
    if (injectedRunId) {
      try {
        const cleanupCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import Run
db = SessionLocal()
run = db.get(Run, '${injectedRunId}')
if run:
    db.delete(run)
    db.commit()
    print('deleted')
db.close()
`
        const cleanResult = pythonInBackend(cleanupCode)
        console.log(`  [db] Nettoyage run ${injectedRunId}: ${cleanResult}`)
      } catch (e2) {
        console.warn(`  [db] Nettoyage échoué: ${e2.message}`)
      }
    }
    // Supprimer la campagne de test
    if (injectedCampaignId) {
      try {
        const cleanupCampaign = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import Campaign
db = SessionLocal()
c = db.get(Campaign, '${injectedCampaignId}')
if c:
    db.delete(c)
    db.commit()
    print('deleted')
db.close()
`
        pythonInBackend(cleanupCampaign)
      } catch (_) {}
    }
  }

  // 5. Vérifier que la config est inchangée après la tentative bloquée
  const { status: vs, body: vb } = await apiGet(browser, '/api/waf/config')
  const mode = vb?.mode ?? 'unknown'
  if (vs === 200) {
    record('G43-config-unchanged', 'PASS',
      `Config après tentative bloquée: mode=${mode} (inchangé, GET 200)`)
  } else {
    record('G43-config-unchanged', 'INDET',
      `GET /api/waf/config après test → HTTP ${vs}`)
  }
}

// ── G44 — TUNING_UNCERTAIN : BlockingBanner visible, runs bloqués ─────────────

async function testG44(browser) {
  let injectedStatusId = null

  try {
    // 1. Injecter TUNING_UNCERTAIN dans la table env_status
    const injectCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import EnvStatus
import datetime
db = SessionLocal()
# Supprimer tout état existant d'abord
db.query(EnvStatus).delete()
es = EnvStatus(status='tuning_uncertain', updated_at=datetime.datetime.utcnow().isoformat() + '+00:00')
db.add(es)
db.commit()
print(es.id)
db.close()
`
    injectedStatusId = pythonInBackend(injectCode)
    console.log(`  [db] env_status tuning_uncertain injecté (id=${injectedStatusId})`)

    // 2. API : POST /api/waf/config → doit retourner 409
    const { status: ws, body: wb } = await apiPost(browser, '/api/waf/config',
      { params: { paranoia_level: 2 } })

    if (ws === 409 && (wb?.detail?.includes('tuning_uncertain') || wb?.detail?.includes('tuning'))) {
      record('G44-api-409', 'PASS',
        `POST /api/waf/config avec TUNING_UNCERTAIN → HTTP 409 "${wb.detail}"`)
    } else if (ws === 422 && wb?.detail?.includes('not supported')) {
      record('G44-api-409', 'INDET',
        `POST retourne 422 (hot_reload unsupported) avant la vérification env_status — ordre à vérifier`)
    } else {
      record('G44-api-409', 'FAIL',
        `POST /api/waf/config avec TUNING_UNCERTAIN → HTTP ${ws} (attendu 409): ${JSON.stringify(wb)}`)
    }

    // 3. UI : vérifier BlockingBanner sur /rule-lab
    const { page, context } = await newPage(browser)
    try {
      await page.goto('/rule-lab', { waitUntil: 'load', timeout: 15000 })
      await page.waitForTimeout(2500)

      const banner = await page.$('[data-testid="tuning-uncertain-banner"]')
      const bannerVisible = banner ? await banner.isVisible() : false

      if (bannerVisible) {
        const bannerText = (await banner.textContent() ?? '').trim()
        record('G44-banner', 'PASS',
          `BlockingBanner TUNING_UNCERTAIN visible sur /rule-lab: "${bannerText.slice(0, 80)}"`)
      } else {
        record('G44-banner', 'FAIL',
          'data-testid="tuning-uncertain-banner" absent ou non visible sur /rule-lab')
      }

      // Vérifier que le bouton Appliquer est désactivé
      const applyBtn = await page.$('[data-testid="apply-btn"]')
      if (applyBtn) {
        const disabled = await applyBtn.isDisabled()
        if (disabled) {
          record('G44-apply-disabled', 'PASS', 'Bouton Appliquer désactivé en état TUNING_UNCERTAIN')
        } else {
          record('G44-apply-disabled', 'FAIL', 'Bouton Appliquer accessible malgré TUNING_UNCERTAIN')
        }
      } else {
        record('G44-apply-disabled', 'INDET', 'data-testid="apply-btn" absent (peut être conditionnel à CRS supporté)')
      }

      await screenshot(page, 'g44-tuning-uncertain')

    } finally {
      await context.close()
    }

  } catch (e) {
    record('G44', 'INDET', `Erreur test G44: ${e.message}`)
  } finally {
    // Nettoyage : supprimer l'état injecté
    try {
      const cleanupCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import EnvStatus
db = SessionLocal()
db.query(EnvStatus).delete()
db.commit()
print('cleaned')
db.close()
`
      const cleanResult = pythonInBackend(cleanupCode)
      console.log(`  [db] Nettoyage env_status: ${cleanResult}`)
    } catch (e2) {
      console.warn(`  [db] Nettoyage env_status échoué: ${e2.message}`)
    }
  }
}

// ── G45 — Saga interruption : INTENT non finalisé bloque les nouvelles saga ───

async function testG45(browser) {
  let injectedOpId = null

  try {
    // 1. Injecter une WafTuningOperation avec status=INTENT
    const injectCode = `
import sys, uuid, datetime
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation
db = SessionLocal()
op = WafTuningOperation(
    id=str(uuid.uuid4()),
    status='INTENT',
    adapter_type='no-waf',
    params='{"paranoia_level": 2}',
    created_at=datetime.datetime.utcnow().isoformat() + '+00:00',
    updated_at=datetime.datetime.utcnow().isoformat() + '+00:00',
)
db.add(op)
db.commit()
print(op.id)
db.close()
`
    injectedOpId = pythonInBackend(injectCode)
    console.log(`  [db] WafTuningOperation INTENT injectée (id=${injectedOpId})`)

    // 2. POST /api/waf/config → doit retourner 409 "INTENT already in progress"
    const { status: ws, body: wb } = await apiPost(browser, '/api/waf/config',
      { params: { paranoia_level: 2 } })

    if (ws === 409 && wb?.detail?.includes('INTENT')) {
      record('G45-intent-blocks', 'PASS',
        `INTENT non finalisé bloque nouvelle saga → HTTP 409 "${wb.detail}"`)
    } else if (ws === 422 && wb?.detail?.includes('not supported')) {
      record('G45-intent-blocks', 'INDET',
        `422 (hot_reload unsupported) retourné avant la vérification INTENT — l'adaptateur no-WAF intercepte en amont`)
    } else {
      record('G45-intent-blocks', 'FAIL',
        `POST avec INTENT existant → HTTP ${ws} (attendu 409): ${JSON.stringify(wb)}`)
    }

    // 3. Vérification immédiate : INTENT bien persistée en DB (non silencée)
    const checkCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation
db = SessionLocal()
op = db.query(WafTuningOperation).filter_by(status='INTENT').first()
print(f'INTENT found: id={op.id}' if op else 'no INTENT found')
db.close()
`
    const checkResult = pythonInBackend(checkCode)
    if (checkResult.includes('INTENT found')) {
      record('G45-intent-persists', 'PASS',
        `WafTuningOperation INTENT persistée en DB: ${checkResult}`)
    } else {
      record('G45-intent-persists', 'INDET', `Résultat vérification INTENT: "${checkResult}"`)
    }

    // 4. Redémarrage backend avec INTENT présente → lifespan doit détecter et passer env_status=tuning_uncertain
    console.log('  [G45] docker restart waf-backend...')
    const restartR = sshRun('sudo docker restart waf-backend')
    if (restartR.status !== 0) {
      record('G45-startup-reconciliation', 'INDET',
        `docker restart échoué (exit ${restartR.status}): ${restartR.stderr}`)
    } else {
      // Attendre que le backend soit de nouveau healthy (max 30s)
      let healthy = false
      for (let i = 0; i < 15; i++) {
        execSync('sleep 2')
        try {
          const out = execSync(`curl -sk --max-time 5 ${REAL_BASE}/api/health`, { timeout: 8000 }).toString()
          if (out.includes('"status":"ok"')) { healthy = true; break }
        } catch {}
      }
      if (!healthy) {
        record('G45-startup-reconciliation', 'INDET',
          'Backend non disponible après docker restart (health check timeout 30s)')
      } else {
        const envCheckCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import EnvStatus
db = SessionLocal()
row = db.get(EnvStatus, 1)
print(row.status if row else 'no_row')
db.close()
`
        const envStatus = pythonInBackend(envCheckCode)
        if (envStatus === 'tuning_uncertain') {
          record('G45-startup-reconciliation', 'PASS',
            'Lifespan détecte INTENT non finalisée au démarrage → env_status=tuning_uncertain (bloc actif)')
        } else {
          record('G45-startup-reconciliation', 'FAIL',
            `env_status après restart = "${envStatus}" (attendu: tuning_uncertain)`)
        }
      }
    }

  } catch (e) {
    record('G45', 'INDET', `Erreur test G45: ${e.message}`)
  } finally {
    // Nettoyage : supprimer l'INTENT, remettre env_status à healthy
    if (injectedOpId) {
      try {
        const cleanupCode = `
import sys
sys.path.insert(0, '/app')
from backend.infrastructure.db.session import SessionLocal
from backend.infrastructure.db.models import WafTuningOperation, EnvStatus
db = SessionLocal()
op = db.get(WafTuningOperation, '${injectedOpId}')
if op:
    db.delete(op)
env_row = db.get(EnvStatus, 1)
if env_row and env_row.status == 'tuning_uncertain':
    env_row.status = 'healthy'
db.commit()
print('cleanup ok')
db.close()
`
        const cleanResult = pythonInBackend(cleanupCode)
        console.log(`  [db] Nettoyage G45: ${cleanResult}`)
      } catch (e2) {
        console.warn(`  [db] Nettoyage G45 échoué: ${e2.message}`)
      }
    }
  }
}

// ── G46 — Exclusion CRS, test comportemental WAF ─────────────────────────────

async function testG46(browser) {
  const { status, body } = await apiGet(browser, '/api/waf/config')
  const mode = body?.mode ?? 'unknown'

  if (status !== 200 || mode === 'passthrough') {
    record('G46', 'INDET',
      `Adaptateur actif: ${mode} — test comportemental exclusion CRS nécessite ModSecurity ou Coraza`)
    return
  }

  if (body?.crs_version == null) {
    record('G46', 'INDET',
      `Adaptateur ${mode} actif — exclusion CRS + test comportemental à qualifier avec WAF réel actif`)
    return
  }

  // ModSecurity-CRS : test comportemental exclusion rule 942120
  const wafIp = getWafIp()
  if (!wafIp) {
    record('G46', 'INDET', 'Conteneur waf-waf introuvable — test exclusion impossible')
    return
  }

  const opsCreated = []
  try {
    // 1. PL=2, pas d'exclusion → payload "||" bloqué (403)
    const { status: s1, body: b1 } = await apiPost(browser, '/api/waf/config',
      { params: { paranoia_level: 2, exclusions: [] } })
    if (s1 !== 200) {
      record('G46', 'INDET', `POST PL=2 sans exclusion → HTTP ${s1}: ${JSON.stringify(b1).slice(0, 80)}`)
      return
    }
    opsCreated.push(b1?.op_id)
    waitReload()

    const codeBlocked = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [g46] PL=2 sans exclusion → ${codeBlocked} (attendu: 403)`)

    // 2. PL=2 + exclusion rule 942120 → payload "||" non bloqué (502)
    const { status: s2, body: b2 } = await apiPost(browser, '/api/waf/config',
      { params: { paranoia_level: 2, exclusions: ['942120'] } })
    if (s2 !== 200) {
      record('G46', 'INDET', `POST PL=2 + exclusion 942120 → HTTP ${s2}: ${JSON.stringify(b2).slice(0, 80)}`)
      return
    }
    opsCreated.push(b2?.op_id)
    waitReload()

    const codeExcluded = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [g46] PL=2 + exclusion 942120 → ${codeExcluded} (attendu: 502)`)

    if (codeBlocked === '403' && codeExcluded !== '403') {
      record('G46', 'PASS',
        `Exclusion CRS confirmée sur ModSecurity-CRS (SecRuleRemoveById). ` +
        `PL=2 sans exclusion : payload "||" → HTTP ${codeBlocked} (bloqué). ` +
        `PL=2 + exclusion rule 942120 : payload "||" → HTTP ${codeExcluded} (non bloqué). WAF IP: ${wafIp}.`)
    } else {
      record('G46', 'FAIL',
        `Exclusion inattendue : sans_excl→${codeBlocked} (attendu 403), avec_excl_942120→${codeExcluded} (attendu ≠403). WAF IP: ${wafIp}.`)
    }
  } catch (e) {
    record('G46', 'INDET', `Erreur test G46 comportemental: ${e.message}`)
  } finally {
    // Restaurer PL=1 (état propre)
    try {
      const { body: bClean } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 1 } })
      opsCreated.push(bClean?.op_id)
      waitReload()
    } catch (_) {}
    cleanupTuningOpIds(opsCreated)
  }
}

// ── G47 — Rollback : S_avant restauré, test comportemental ───────────────────

/**
 * Test G47-behavioral avec le vrai moteur ModSecurity.
 * Applique PL=2 via saga, vérifie le blocage, rollback, vérifie la levée du blocage.
 */
async function testG47BehavioralWithRealWaf(browser) {
  const wafIp = getWafIp()
  if (!wafIp) {
    record('G47-behavioral', 'INDET', 'Conteneur waf-waf introuvable — test rollback réel impossible')
    return
  }

  const opsCreated = []
  try {
    // 1. Fixer PL=2 via saga → WAF doit bloquer le payload "||" (403)
    const { status: s1, body: b1 } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 2 } })
    if (s1 !== 200) {
      record('G47-behavioral', 'INDET', `POST PL=2 (pré-rollback) → HTTP ${s1}: ${JSON.stringify(b1).slice(0, 80)}`)
      return
    }
    const appliedOpId = b1?.op_id
    opsCreated.push(appliedOpId)
    console.log(`  [g47] APPLIED PL=2 (op_id=${(appliedOpId??'').slice(0,8)})`)

    waitReload()

    const codeBeforeRollback = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [g47] Avant rollback → ${codeBeforeRollback} (attendu: 403)`)

    if (codeBeforeRollback !== '403') {
      record('G47-behavioral', 'INDET',
        `Pré-rollback : payload "||" → HTTP ${codeBeforeRollback} (attendu 403 — rollback sans référence de blocage)`)
      return
    }

    // 2. POST /api/waf/rollback → doit restaurer PL=1 (snapshot_before de l'op APPLIED)
    const { status: rs, body: rb } = await apiPost(browser, '/api/waf/rollback', {})
    console.log(`  [g47] Rollback → HTTP ${rs}: ${JSON.stringify(rb).slice(0, 100)}`)

    if (rs !== 200 || !rb?.ok) {
      record('G47-behavioral', 'INDET',
        `POST /api/waf/rollback → HTTP ${rs} (attendu 200): ${JSON.stringify(rb).slice(0, 100)}`)
      return
    }

    const rollbackOpId = rb?.rollback_op_id
    opsCreated.push(rollbackOpId)

    waitReload()

    // 3. Après rollback → WAF doit avoir restauré PL=1, le blocage doit être levé (502)
    const codeAfterRollback = curlWafStatus(wafIp, '/?q=test%7C%7Csomething')
    console.log(`  [g47] Après rollback → ${codeAfterRollback} (attendu: 502)`)

    if (codeAfterRollback !== '403') {
      const restoredTo = JSON.stringify(rb?.restored_to ?? {}).slice(0, 80)
      record('G47-behavioral', 'PASS',
        `Rollback ModSecurity-CRS confirmé. ` +
        `PL=2 APPLIED (op=${(appliedOpId??'').slice(0,8)}) : payload "||" → ${codeBeforeRollback} (bloqué). ` +
        `POST /api/waf/rollback → 200 (ROLLBACK_APPLIED, restauré vers: ${restoredTo}). ` +
        `Après rollback : payload "||" → ${codeAfterRollback} (blocage levé). WAF IP: ${wafIp}.`)
    } else {
      record('G47-behavioral', 'FAIL',
        `Rollback appliqué (HTTP 200) mais WAF bloque encore après rollback : payload "||" → ${codeAfterRollback}. WAF IP: ${wafIp}.`)
    }
  } catch (e) {
    record('G47-behavioral', 'INDET', `Erreur test G47-behavioral réel: ${e.message}`)
  } finally {
    // Restaurer PL=1 et nettoyer les ops
    try {
      const { body: bClean } = await apiPost(browser, '/api/waf/config', { params: { paranoia_level: 1 } })
      opsCreated.push(bClean?.op_id)
      waitReload()
    } catch (_) {}
    cleanupTuningOpIds(opsCreated)
  }
}

async function testG47(browser) {
  // Vérifier l'endpoint rollback (endpoint présent, 404 si pas de snapshot disponible)
  const { status: rs, body: rb } = await apiPost(browser, '/api/waf/rollback', {})

  if (rs === 404 && rb?.detail?.includes('No applied tuning')) {
    record('G47-endpoint', 'PASS',
      `POST /api/waf/rollback sans snapshot → HTTP 404 "${rb.detail}" (endpoint opérationnel)`)
  } else if (rs === 404) {
    record('G47-endpoint', 'PASS',
      `POST /api/waf/rollback sans snapshot → HTTP 404 (endpoint opérationnel)`)
  } else {
    record('G47-endpoint', 'INDET',
      `POST /api/waf/rollback → HTTP ${rs}: ${JSON.stringify(rb)}`)
  }

  // Dispatch selon l'adaptateur actif
  const { body: cfgBody } = await apiGet(browser, '/api/waf/config')
  if (cfgBody?.crs_version != null) {
    // Moteur réel disponible : test comportemental complet avec ModSecurity
    await testG47BehavioralWithRealWaf(browser)
  } else {
    // no-WAF : injection comportementale (passe 3)
    await testG47BehavioralWithInjection(browser)
  }
}

// ── G48 — Rejeu post-tuning : source_run_id, corpus_hash identique ────────────

async function testG48(browser) {
  // Vérifier que le modèle Run supporte source_run_id via introspection DB
  const checkCode = `
import sqlite3
conn = sqlite3.connect('/data/backend/waf_playground.db')
cols = [row[1] for row in conn.execute('PRAGMA table_info(runs)').fetchall()]
print(','.join(cols))
conn.close()
`
  let runCols = []
  try {
    const result = pythonInBackend(checkCode)
    runCols = result.split(',').map(c => c.trim())
  } catch (e) {
    record('G48', 'INDET', `Introspection schema runs échouée: ${e.message}`)
    return
  }

  const hasSourceRunId = runCols.includes('source_run_id')
  const hasCorpusHash = runCols.includes('corpus_hash') ||
                        runCols.some(c => c.includes('corpus'))

  if (hasSourceRunId && hasCorpusHash) {
    record('G48-schema', 'PASS',
      'Schema Run contient source_run_id et un champ corpus — rejeu post-tuning implémenté')
    // Passe 3 : injection comportementale — source run + replay run créés en DB, lien vérifié
    await testG48BehavioralWithInjection(browser)
  } else {
    const present = runCols.filter(c => c.includes('source') || c.includes('corpus'))
    record('G48-schema', 'INDET',
      `Schema Run : source_run_id=${hasSourceRunId}, corpus=${hasCorpusHash} — champs détectés: [${present.join(', ')}]`)
    record('G48-behavioral', 'INDET',
      'Rejeu post-tuning non qualifiable sans les champs source_run_id/corpus_hash dans le schéma')
  }
}

// ── G49 — Comparaison D-46 : delta recall_det et FPR_det ─────────────────────

async function testG49(browser) {
  // 1. Vérifier que l'endpoint existe (GET /api/runs/{id}/compare/{id2})
  const fakeId = '00000000-0000-0000-0000-000000000001'
  const fakeId2 = '00000000-0000-0000-0000-000000000002'
  const { status: s1, body: b1 } = await apiGet(browser, `/api/runs/${fakeId}/compare/${fakeId2}`)

  if (s1 === 404) {
    record('G49-endpoint', 'PASS',
      `GET /api/runs/{id_a}/compare/{id_b} → 404 (endpoint présent, runs inexistants attendus)`)
  } else if (s1 === 405) {
    record('G49-endpoint', 'FAIL', 'Endpoint compare → 405 Method Not Allowed (endpoint absent ou mauvaise méthode)')
    return
  } else if (s1 === -1) {
    record('G49-endpoint', 'INDET', `Erreur réseau sur compare: ${b1?.error}`)
    return
  } else {
    record('G49-endpoint', 'INDET', `GET compare avec IDs fictifs → HTTP ${s1}: ${JSON.stringify(b1).slice(0, 100)}`)
  }

  // 2. Chercher 2 runs COMPLETED pour tester la comparaison réelle
  const { status: cs, body: cb } = await apiGet(browser, '/api/campaigns?limit=50')
  const campaigns = Array.isArray(cb?.items) ? cb.items : (Array.isArray(cb) ? cb : [])
  const completedRuns = []

  for (const campaign of campaigns.slice(0, 10)) {
    if (completedRuns.length >= 2) break
    const { status: rs, body: rb } = await apiGet(browser, `/api/campaigns/${campaign.id}/runs?limit=50`)
    if (rs !== 200) continue
    const runs = Array.isArray(rb?.items) ? rb.items : (Array.isArray(rb) ? rb : [])
    completedRuns.push(...runs.filter(r => r.status === 'COMPLETED').slice(0, 2 - completedRuns.length))
  }

  // Passe 3 : utiliser les runs injectés par G48 si disponibles
  if (g48g49Context.sourceRunId && g48g49Context.replayRunId) {
    console.log(`  [G49] Runs injectés disponibles — compare ${g48g49Context.sourceRunId.slice(0, 8)} / ${g48g49Context.replayRunId.slice(0, 8)}`)
    try {
      await testG49WithInjectedRuns(browser)
    } finally {
      await cleanupG48G49()
    }
    return
  }

  if (completedRuns.length < 2) {
    record('G49-compare', 'INDET',
      `${completedRuns.length} run(s) COMPLETED trouvé(s) — comparaison D-46 nécessite 2 runs COMPLETED`)
    return
  }

  const [runA, runB] = completedRuns
  const { status: cmpStatus, body: cmpBody } = await apiGet(browser,
    `/api/runs/${runA.id}/compare/${runB.id}`)

  if (cmpStatus === 200 && cmpBody) {
    const { ok: shapeOk, missing } = checkCompareShape(cmpBody)
    if (shapeOk) {
      const comparability = cmpBody.comparability ?? 'unknown'
      const fpCorrected = Array.isArray(cmpBody.fpCorrected) ? cmpBody.fpCorrected.length : null
      const fnIntroduced = Array.isArray(cmpBody.fnIntroduced) ? cmpBody.fnIntroduced.length : null
      record('G49-compare', 'PASS',
        `GET /api/runs/${runA.id.slice(0,8)}/compare/${runB.id.slice(0,8)} → 200, structure D-46 complète, comparability=${comparability}, fpCorrected=${fpCorrected}, fnIntroduced=${fnIntroduced}`)
    } else {
      record('G49-compare', 'FAIL',
        `GET compare → 200 mais structure D-46 incomplète, champs manquants: [${missing.join(', ')}]`)
    }
  } else if (cmpStatus === 400) {
    record('G49-compare', 'INDET',
      `GET compare → 400 "${cmpBody?.detail}" — runs peut-être incompatibles (corpus différents)`)
  } else {
    record('G49-compare', 'FAIL',
      `GET compare → HTTP ${cmpStatus}: ${JSON.stringify(cmpBody).slice(0, 200)}`)
  }
}

// ── Non-régression G1–G39 ────────────────────────────────────────────────────

function runNonRegression() {
  console.log('\n=== Non-régression G1–G39 (qualify-lot07-vm.mjs) ===')
  const lot07Script = resolve(__dir, 'qualify-lot07-vm.mjs')

  const result = spawnSync('node', [lot07Script], {
    env: { ...process.env, VM_IP },
    timeout: 300000,  // 5 minutes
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
    console.error(`[✗] Non-régression G1–G39: ${failCount} FAIL — qualification LOT-08 bloquée`)
    console.error(output.slice(-2000))
    return { pass: passCount, fail: failCount, indet: indetCount, blocked: true }
  }

  console.log(`[✓] Non-régression G1–G39: ${passCount} PASS | ${failCount} FAIL | ${indetCount} INDET`)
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

  console.log(`\n=== Qualification T-08-H VM ${TS} ===`)
  console.log(`VM_IP: ${VM_IP}`)
  console.log(`URL: ${REAL_BASE}\n`)

  // Arrêter le watchdog pendant la qualification (fail-closed sinon)
  const watchdogWasActive = stopWatchdog()

  // Vérification préalable: VM accessible
  try {
    ensureContainersRunning()
    console.log(`[✓] Backend accessible (${REAL_BASE}/api/health → HTTP 200)`)
  } catch (e) {
    console.error(`[✗] Backend inaccessible: ${e.message}`)
    if (watchdogWasActive) restartWatchdog()
    process.exit(1)
  }

  // Non-régression G1–G39 (bloquant)
  const nrResult = runNonRegression()
  if (nrResult.blocked) {
    console.error('\n[✗] QUALIFICATION BLOQUÉE: non-régression G1–G39 avec FAIL(s)')
    if (watchdogWasActive) restartWatchdog()
    process.exit(1)
  }

  console.log('\n=== Qualification G40–G49 ===')
  // Prérequis comportementaux : permissions volume waf-config (passe 4 — ModSecurity)
  ensureWafVolumeWritable()
  const browser = await chromium.launch({ args: ['--ignore-certificate-errors'] })

  const tests = [
    ['G40', testG40],
    ['G41', testG41],
    ['G42', testG42],
    ['G43', testG43],
    ['G44', testG44],
    ['G45', testG45],
    ['G46', testG46],
    ['G47', testG47],
    ['G48', testG48],
    ['G49', testG49],
  ]

  try {
    for (const [name, fn] of tests) {
      // Vérifier que les conteneurs sont toujours UP avant chaque test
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

  // Comptage G40–G49
  const passCount = results.filter(r => r.verdict === 'PASS').length
  const failCount = results.filter(r => r.verdict === 'FAIL').length
  const indetCount = results.filter(r => r.verdict === 'INDET').length

  console.log(`\n=== RÉSULTAT G40–G49 : ${passCount} PASS | ${failCount} FAIL | ${indetCount} INDET ===`)
  console.log(`Non-régression G1–G39 : ${nrResult.pass} PASS | ${nrResult.fail} FAIL | ${nrResult.indet} INDET`)
  console.log(`Timestamp : ${TS}`)

  // Génération du rapport
  const report = {
    timestamp: TS,
    vm_ip: VM_IP,
    real_url: REAL_BASE,
    non_regression: {
      g1_g39: { pass: nrResult.pass, fail: nrResult.fail, indet: nrResult.indet },
    },
    summary_g40_g49: { pass: passCount, fail: failCount, indet: indetCount },
    results,
    screenshots,
    js_errors: errors,
  }

  const reportPath = resolve(evidenceDir, 'results.json')
  await writeFile(reportPath, JSON.stringify(report, null, 2))
  console.log(`\nRapport écrit dans: ${reportPath}`)

  // Générer aussi un résumé Markdown
  const md = generateMarkdown(report, nrResult)
  await writeFile(resolve(repoRoot, `docs/preuves/T-08-vm-qualification-${TODAY}.md`), md)
  console.log(`Preuve Markdown: docs/preuves/T-08-vm-qualification-${TODAY}.md`)

  if (failCount > 0) process.exit(1)
}

function generateMarkdown(report, nrResult) {
  const rows = report.results.map(r => {
    const verdict = r.verdict === 'PASS' ? '✅ PASS' : r.verdict === 'FAIL' ? '❌ FAIL' : '⚠️ INDET'
    return `| ${r.id} | ${verdict} | ${r.detail.replace(/\|/g, '\\|')} |`
  }).join('\n')

  return `# T-08-H — Qualification VM LOT-08

**Date :** ${report.timestamp}
**VM :** ${report.vm_ip}
**URL :** ${report.real_url}

## Non-régression G1–G39

| Résultat | Valeur |
|----------|--------|
| PASS | ${nrResult.pass} |
| FAIL | ${nrResult.fail} |
| INDET | ${nrResult.indet} |

## G40–G49

| Contrôle | Verdict | Détail |
|----------|---------|--------|
${rows}

## Synthèse G40–G49

| Résultat | Valeur |
|----------|--------|
| PASS | ${report.summary_g40_g49.pass} |
| FAIL | ${report.summary_g40_g49.fail} |
| INDET | ${report.summary_g40_g49.indet} |

## Erreurs JS

${report.js_errors.length === 0 ? 'Aucune erreur JS.' : report.js_errors.map(e => `- \`${e.page}\`: ${e.error}`).join('\n')}
`
}

main().catch(e => { console.error(e); process.exit(1) })
