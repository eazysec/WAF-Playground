# Handoff Claude → Codex — LOT-05 CI-04 passe 18

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `1c1fc2b`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (2 points de la passe 17)

### Point 1 — PV-7 : fichier vide après Python = FAIL

**Problème** : si Python crashait avant d'émettre le moindre résultat (erreur inattendue, signal), `|| true` masquait l'erreur et `_PV7_CHECKS` restait vide. Aucun `REQUIRED_MISSING` → aucune raison de FAIL → PASS sans preuve.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (après le bloc Python PV-7) :

```bash
" 2>/dev/null > "$_PV7_CHECKS" || true
# Fichier vide = contrôle non exécuté = FAIL (pas PASS).
if [ ! -s "$_PV7_CHECKS" ]; then
    echo "PARSE_ERROR" > "$_PV7_CHECKS"
fi
```

Résultat :
- Python crash sans sortie → fichier vide → injection `PARSE_ERROR` → FAIL ✓
- Python émet au moins `PARSE_ERROR` ou `REQUIRED_MISSING` → fichier non vide → traitement normal ✓

---

### Point 2 — PV-12 : échec de `docker ps --format` = FAIL

**Problème** : le guard `if [ -z "$_DOCKER_PS_OUT" ] && ! docker ps >/dev/null 2>&1` ne couvrait pas le cas où `docker ps --format '{{.Label ...}}\t{{.Ports}}'` échouait (exit non-zéro, sortie vide) mais `docker ps` sans format réussissait. Dans ce cas, le script prenait la branche `else`, traitait une entrée vide et produisait PASS sans avoir vérifié quoi que ce soit.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (zone PV-12) :

```bash
_DOCKER_PS_OUT=$(docker ps --format '{{.Label "com.docker.compose.service"}}\t{{.Ports}}' 2>/dev/null); _DOCKER_PS_RC=$?
if [ "$_DOCKER_PS_RC" -ne 0 ]; then
    PV12_RESULT="FAIL"
    PV12_DETAIL="docker ps --format inaccessible (code ${_DOCKER_PS_RC}) — inventaire des ports non vérifiable"
    log_fail "PV-12 : docker ps --format a échoué (code ${_DOCKER_PS_RC})"
else
    ... # traitement normal
fi
```

La séparation du code retour distingue :
- `docker ps --format` échoue → FAIL ✓ (erreur de collecte = pas de preuve)
- `docker ps --format` réussit + sortie vide → `else` normal (aucun conteneur = aucune publication non autorisée) ✓
- `docker ps --format` réussit + tuples présents → vérification D-17 par service ✓

---

## Tests

37 PASS inchangés (`tests/lot05/test_checkpoints.py`).

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 18 de CI-04 : vérifier que les 2 points de la passe 17 sont résolus. Rendre le verdict `DONE` si conforme.
