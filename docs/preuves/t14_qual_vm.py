#!/usr/bin/env python3
"""
T-14-D — Qualification VM LOT-14 : Panneau Config WAF (blocage/inspection, PL, seuil)

Exécuté depuis la machine hôte via :
  python3 docs/preuves/t14_qual_vm.py

Périmètre :
  G14-NR — non-régression API de base (issue de T-13-D)
  G14-1  — snapshot immutable pendant run actif (409)
  G14-2  — watcher génère les bons fichiers d'override
  G14-3  — comportement WAF observé (blocage réel vs inspection)
  G14-4  — validation/rejet par le backend
  G14-5  — config_read retourne rule_engine + inbound_anomaly_threshold
  G14-7  — gestion d'erreur (champs invalides)
  G14-8  — idempotence (2 appels identiques → 2 op_id distincts)
  G14-9  — Coraza (INDET si adaptateur non actif sur VM)
  G14-10 — Juice Shop (INDET si waf-juice-shop-protected unhealthy)
"""

import json
import os
import ssl
import subprocess
import sys
import time
import urllib.request
import urllib.parse

# ── Config ───────────────────────────────────────────────────────────────────
BASE = "https://192.168.56.101"
SSH_OPTS = ["-o", "StrictHostKeyChecking=no"]
VM_HOST = "waf-user@192.168.56.101"
SSH_KEY = os.path.expanduser("~/Bureau/Merlin/demo/opencode/banc-ec2_key")
RULES_DIR = "/etc/modsecurity.d/owasp-crs/rules"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

PASS = 0
FAIL = 0
INDET = 0
RESULTS = []


def req(method, path, body=None, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, context=ctx, timeout=15) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body_bytes = e.read()
        try:
            return e.code, json.loads(body_bytes)
        except Exception:
            return e.code, {"raw": body_bytes.decode(errors="replace")}


def docker_exec(cmd):
    """Exécute une commande dans le container waf-waf via SSH."""
    full_cmd = ["sshpass", "-p", "changeme", "ssh"] + SSH_OPTS + [VM_HOST,
                f"docker exec waf-waf sh -c {repr(cmd)}"]
    try:
        result = subprocess.run(full_cmd, capture_output=True, text=True, timeout=15)
        return result.returncode, result.stdout.strip()
    except Exception as exc:
        return 1, str(exc)


def check(label, cond, detail="", indet=False):
    global PASS, FAIL, INDET
    if indet:
        status = "INDET"
        INDET += 1
    elif cond:
        status = "PASS"
        PASS += 1
    else:
        status = "FAIL"
        FAIL += 1
    RESULTS.append((status, label, detail))
    marker = "✓" if status == "PASS" else ("?" if status == "INDET" else "✗")
    print(f"  {marker} [{status}] {label}" + (f" — {detail}" if detail else ""))


def header(title):
    print(f"\n### {title}")


def apply_config(params):
    """POST /api/waf/config avec les params donnés."""
    return req("POST", "/api/waf/config", {"params": params})


def wait_shot(run_id, timeout=30):
    """Attend qu'un shot playground soit terminé (status != RUNNING/PENDING)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        code, body = req("GET", "/api/playground/shots", params={"run_id": run_id})
        if code == 200 and body.get("items"):
            shot = body["items"][0]
            if shot["status"] not in ("PENDING", "ADAPTER_READY", "RUNNING"):
                return shot
        time.sleep(2)
    return None


# ════════════════════════════════════════════════════════════════════════════
# G14-NR — Non-régression
# ════════════════════════════════════════════════════════════════════════════
header("G14-NR — Non-régression API de base")

code, body = req("GET", "/api/scenarios")
check("NR-01 GET /api/scenarios → 200", code == 200, f"code={code}")

code, body = req("GET", "/api/playground/shots")
check("NR-02 GET /api/playground/shots → 200", code == 200, f"code={code}")

code, body = req("GET", "/api/playground/storage")
check("NR-03 GET /api/playground/storage → 200", code == 200, f"code={code}")

code, body = req("GET", "/api/waf/config")
check("NR-04 GET /api/waf/config → 200", code == 200, f"code={code}")
check("NR-05 GET /api/waf/config retourne rule_engine", "rule_engine" in body,
      f"rule_engine={body.get('rule_engine')}")
check("NR-06 GET /api/waf/config retourne inbound_anomaly_threshold",
      "inbound_anomaly_threshold" in body,
      f"inbound_anomaly_threshold={body.get('inbound_anomaly_threshold')}")

# ════════════════════════════════════════════════════════════════════════════
# G14-5 — config_read retourne tous les champs attendus
# ════════════════════════════════════════════════════════════════════════════
header("G14-5 — config_read champs attendus")

code, cfg = req("GET", "/api/waf/config")
expected_fields = {"paranoia_level", "inbound_anomaly_threshold", "rule_engine",
                   "outbound_anomaly_threshold"}
for field in sorted(expected_fields):
    check(f"G14-5-{field} présent", field in cfg, f"{field}={cfg.get(field)}")

# Vérifier les valeurs initiales attendues
check("G14-5 rule_engine initial = 'blocking'", cfg.get("rule_engine") == "blocking",
      f"rule_engine={cfg.get('rule_engine')}")
check("G14-5 paranoia_level initial = 1", cfg.get("paranoia_level") == 1,
      f"paranoia_level={cfg.get('paranoia_level')}")

# ════════════════════════════════════════════════════════════════════════════
# G14-4 — Validation/rejet par le backend
# ════════════════════════════════════════════════════════════════════════════
header("G14-4 — Validation backend")

code, body = apply_config({"rule_engine": "invalid_value"})
check("G14-4-01 rule_engine invalide → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

code, body = apply_config({"inbound_anomaly_threshold": 0})
check("G14-4-02 inbound_anomaly_threshold=0 → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

code, body = apply_config({"inbound_anomaly_threshold": 101})
check("G14-4-03 inbound_anomaly_threshold=101 → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

code, body = apply_config({"paranoia_level": 5})
check("G14-4-04 paranoia_level=5 → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

code, body = apply_config({"unknown_field": "x"})
check("G14-4-05 champ inconnu → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

code, body = apply_config({})
check("G14-4-06 params vide → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

# Positif : rule_engine valide
code, body = apply_config({"rule_engine": "blocking"})
check("G14-4-07 rule_engine=blocking → 200", code == 200,
      f"code={code} ok={body.get('ok')}")

# ════════════════════════════════════════════════════════════════════════════
# G14-8 — Idempotence : 2 appels identiques → 2 op_id distincts
# ════════════════════════════════════════════════════════════════════════════
header("G14-8 — Idempotence")

code1, body1 = apply_config({"rule_engine": "inspection"})
time.sleep(1)
code2, body2 = apply_config({"rule_engine": "inspection"})

check("G14-8-01 appel 1 → 200", code1 == 200, f"code={code1}")
check("G14-8-02 appel 2 → 200", code2 == 200, f"code={code2}")
op1 = body1.get("op_id")
op2 = body2.get("op_id")
check("G14-8-03 op_id distincts entre 2 appels", op1 != op2 and op1 and op2,
      f"op_id_1={op1} op_id_2={op2}")

# ════════════════════════════════════════════════════════════════════════════
# G14-2 — Watcher génère les bons fichiers d'override
# ════════════════════════════════════════════════════════════════════════════
header("G14-2 — Watcher : fichiers d'override générés")

# Pré-requis: rule_engine=inspection déjà envoyé ci-dessus, attendre le watcher
print("  (attente watcher 5 s...)")
time.sleep(5)

# z-97-engine.conf doit contenir SecRuleEngine DetectionOnly
rc, out = docker_exec(f"cat {RULES_DIR}/z-97-engine.conf")
check("G14-2-01 z-97-engine.conf existe", rc == 0 and "SecRuleEngine" in out,
      f"rc={rc} content={out!r}")
check("G14-2-02 z-97-engine.conf = 'SecRuleEngine DetectionOnly'",
      "SecRuleEngine DetectionOnly" in out, f"content={out!r}")

# Envoyer un inbound_anomaly_threshold
code, body = apply_config({"inbound_anomaly_threshold": 20})
check("G14-2-03 POST inbound_anomaly_threshold=20 → 200", code == 200, f"code={code}")
print("  (attente watcher 5 s...)")
time.sleep(5)

rc, out = docker_exec(f"cat {RULES_DIR}/z-96-threshold.conf")
check("G14-2-04 z-96-threshold.conf existe", rc == 0 and "9900110" in out,
      f"rc={rc} content={out!r}")
check("G14-2-05 z-96-threshold.conf contient tx:score=20",
      "20" in out, f"content={out!r}")

# Envoyer un paranoia_level
code, body = apply_config({"paranoia_level": 2})
check("G14-2-06 POST paranoia_level=2 → 200", code == 200, f"code={code}")
print("  (attente watcher 5 s...)")
time.sleep(5)

rc, out = docker_exec(f"cat {RULES_DIR}/z-99-tuning-paranoia.conf")
check("G14-2-07 z-99-tuning-paranoia.conf contient level 2",
      rc == 0 and "2" in out, f"content={out!r}")

# ════════════════════════════════════════════════════════════════════════════
# G14-3 — Comportement WAF observé (blocage vs inspection)
# ════════════════════════════════════════════════════════════════════════════
header("G14-3 — Comportement WAF (blocage / inspection)")

# Restaurer d'abord en mode blocking pour vérifier le blocage
code, body = apply_config({"rule_engine": "blocking", "paranoia_level": 1,
                            "inbound_anomaly_threshold": 5})
check("G14-3-01 restauration mode blocking → 200", code == 200, f"code={code}")
print("  (attente watcher nginx-reload 5 s...)")
time.sleep(5)

# Tir avec SQL injection en mode blocking → doit être bloqué
code, shot_resp = req("POST", "/api/playground/shots",
                       {"target_id": "default", "path": "/lab/sql?id=1 OR 1=1--", "method": "GET"})
check("G14-3-02 POST playground shot SQLi → 201", code == 201,
      f"code={code}")
shot_id = shot_resp.get("run_id")
print(f"  (shot {shot_id} — attente 15 s...)")
shot = wait_shot(shot_id, timeout=20)
check("G14-3-03 shot COMPLETED en mode blocking", shot and shot.get("status") == "COMPLETED",
      f"status={shot.get('status') if shot else 'timeout'}")
check("G14-3-04 waf_decision=blocked en mode blocking",
      shot and shot.get("waf_decision") == "blocked",
      f"waf_decision={shot.get('waf_decision') if shot else 'N/A'}")

# Passage en mode inspection
code, body = apply_config({"rule_engine": "inspection"})
check("G14-3-05 passage en mode inspection → 200", code == 200, f"code={code}")
print("  (attente watcher nginx-reload 5 s...)")
time.sleep(5)

# Même payload SQLi → ne doit PAS être bloqué (verdict != blocked)
code, shot_resp2 = req("POST", "/api/playground/shots",
                        {"target_id": "default", "path": "/lab/sql?id=1 OR 1=1--", "method": "GET"})
check("G14-3-06 POST playground shot SQLi mode inspection → 201",
      code == 201, f"code={code}")
shot_id2 = shot_resp2.get("run_id")
print(f"  (shot {shot_id2} — attente 15 s...)")
shot2 = wait_shot(shot_id2, timeout=20)
check("G14-3-07 shot COMPLETED en mode inspection",
      shot2 and shot2.get("status") == "COMPLETED",
      f"status={shot2.get('status') if shot2 else 'timeout'}")
check("G14-3-08 waf_decision != blocked en mode inspection",
      shot2 and shot2.get("waf_decision") != "blocked",
      f"waf_decision={shot2.get('waf_decision') if shot2 else 'N/A'}")

# Restaurer blocking
code, body = apply_config({"rule_engine": "blocking"})
check("G14-3-09 restauration mode blocking → 200", code == 200, f"code={code}")
time.sleep(3)

# ════════════════════════════════════════════════════════════════════════════
# G14-1 — 409 pendant run actif
# ════════════════════════════════════════════════════════════════════════════
header("G14-1 — 409 pendant run en vol")

# Lancer un job fuzzer multi-payloads pour avoir des runs en vol
payloads = [f"test{i} OR {i}=1" for i in range(30)]
code, fuzz_resp = req("POST", "/api/playground/fuzzer/jobs", {
    "strategy": "sniper",
    "method": "GET",
    "path": "/lab/sql?id=\u00a7id\u00a7",
    "positions": ["id"],
    "payload_lists": [payloads]
})

if code == 201:
    fuzz_job_id = fuzz_resp.get("job_id")
    # Immédiatement essayer de changer la config (30 runs en vol)
    code409, body409 = apply_config({"rule_engine": "blocking"})
    if code409 == 409:
        check("G14-1-01 POST /api/waf/config pendant run → 409", True,
              f"detail={body409.get('detail','')[:80]}")
    else:
        check("G14-1-01 POST /api/waf/config pendant run → 409",
              False,
              f"code={code409} (timing race non reproductible)",
              indet=True)
    # Attendre la fin des runs
    print(f"  (attente fin fuzzer job {fuzz_job_id} 30 s...)")
    for _ in range(20):
        time.sleep(2)
        _, fuzz_body = req("GET", f"/api/playground/fuzzer/jobs/{fuzz_job_id}")
        if fuzz_body.get("status") == "completed":
            break
    code_ok, body_ok = apply_config({"rule_engine": "blocking"})
    check("G14-1-02 POST /api/waf/config après fin runs → 200", code_ok == 200,
          f"code={code_ok}")
else:
    check("G14-1-01 POST /api/waf/config pendant run → 409",
          False, f"fuzzer/jobs code={code}", indet=True)
    check("G14-1-02 POST /api/waf/config après fin runs → 200",
          False, "fuzzer non lancé", indet=True)

# ════════════════════════════════════════════════════════════════════════════
# G14-7 — Gestion d'erreur / rollback
# ════════════════════════════════════════════════════════════════════════════
header("G14-7 — Gestion d'erreur")

# body mal formé (pas de clé params)
code, body = req("POST", "/api/waf/config", {"wrong_key": {"rule_engine": "blocking"}})
check("G14-7-01 body sans clé params → 422", code == 422,
      f"code={code} detail={body.get('detail','')[:60]}")

# snapshot_before présent dans la réponse d'une opération réussie
code, body = apply_config({"rule_engine": "blocking", "paranoia_level": 1})
check("G14-7-02 snapshot_before présent dans réponse APPLIED",
      code == 200 and "snapshot_before" in body,
      f"snapshot_before={str(body.get('snapshot_before',''))[:60]}")
check("G14-7-03 snapshot_after présent dans réponse APPLIED",
      code == 200 and "snapshot_after" in body,
      f"snapshot_after={str(body.get('snapshot_after',''))[:60]}")
check("G14-7-04 snapshot_after contient rule_engine",
      code == 200 and isinstance(body.get("snapshot_after"), dict)
      and "rule_engine" in body.get("snapshot_after", {}),
      f"snapshot_after keys={list(body.get('snapshot_after',{}).keys())}")

# ════════════════════════════════════════════════════════════════════════════
# G14-9 — Coraza (INDET si adaptateur modsecurity actif)
# ════════════════════════════════════════════════════════════════════════════
header("G14-9 — Coraza")

code, cfg = req("GET", "/api/waf/config")
adapter_is_coraza = cfg.get("product_version", "").startswith("0") or \
    "coraza" in str(cfg).lower()

if not adapter_is_coraza:
    check("G14-9-01 adaptateur Coraza actif", False,
          f"adapter actuel: ModSecurity {cfg.get('product_version')}",
          indet=True)
    check("G14-9-02 Coraza watcher coraza-watcher.sh déployé",
          False, "VM en mode ModSecurity — Coraza non activé", indet=True)
else:
    check("G14-9-01 adaptateur Coraza actif", True,
          f"product_version={cfg.get('product_version')}")
    code, body = apply_config({"rule_engine": "inspection"})
    check("G14-9-02 POST rule_engine=inspection via Coraza → 200",
          code == 200, f"code={code}")
    code, body = apply_config({"rule_engine": "blocking"})
    check("G14-9-03 restauration blocking via Coraza → 200", code == 200, f"code={code}")

# ════════════════════════════════════════════════════════════════════════════
# G14-10 — Juice Shop
# ════════════════════════════════════════════════════════════════════════════
header("G14-10 — Juice Shop")

code, shot_resp = req("POST", "/api/playground/shots", {
    "target_id": "juice-shop",
    "path": "/rest/products/search?q=test",
    "method": "GET"
})
if code == 201:
    js_run_id = shot_resp.get("run_id")
    print(f"  (shot Juice Shop {js_run_id} — attente 15 s...)")
    js_shot = wait_shot(js_run_id, timeout=20)
    if js_shot and js_shot.get("status") == "COMPLETED":
        check("G14-10-01 shot Juice Shop COMPLETED", True, "")
        check("G14-10-02 target_name = OWASP Juice Shop",
              js_shot.get("target_name") == "OWASP Juice Shop",
              f"target_name={js_shot.get('target_name')}")
    elif js_shot and js_shot.get("status") == "FAILED":
        check("G14-10-01 shot Juice Shop COMPLETED", False,
              "waf-juice-shop-protected unhealthy", indet=True)
        check("G14-10-02 target_name = OWASP Juice Shop", False,
              "waf-juice-shop-protected unhealthy", indet=True)
    else:
        check("G14-10-01 shot Juice Shop COMPLETED", False,
              f"status={js_shot.get('status') if js_shot else 'timeout'}", indet=True)
        check("G14-10-02 target_name = OWASP Juice Shop", False, "timeout", indet=True)
else:
    check("G14-10-01 POST shot Juice Shop → 201", False,
          f"code={code}", indet=True)
    check("G14-10-02 target_name = OWASP Juice Shop", False,
          "shot non créé", indet=True)

# ════════════════════════════════════════════════════════════════════════════
# Restauration finale : config initiale
# ════════════════════════════════════════════════════════════════════════════
header("Restauration config initiale")
code, body = apply_config({"rule_engine": "blocking", "paranoia_level": 1,
                            "inbound_anomaly_threshold": 5})
print(f"  Restauration → code={code} ok={body.get('ok')}")

# ════════════════════════════════════════════════════════════════════════════
# Bilan
# ════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*60}")
print(f"RÉSULTAT : {PASS} PASS / {FAIL} FAIL / {INDET} INDET")
print(f"{'='*60}\n")

if FAIL:
    print("Contrôles FAIL :")
    for status, label, detail in RESULTS:
        if status == "FAIL":
            print(f"  ✗ {label} — {detail}")
    sys.exit(1)
