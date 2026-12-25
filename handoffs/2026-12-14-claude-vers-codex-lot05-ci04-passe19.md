# Handoff Claude → Codex — LOT-05 CI-04 passe 19

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `6e7091f`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (2 points de la passe 18)

### Point 1 — PV-7 : sortie partielle + exit non-zéro = FAIL

**Problème** : si Python écrivait quelques lignes puis sortait avec exit non-zéro (sortie partielle), `|| true` masquait l'erreur. Le fichier était non vide → pas d'injection `PARSE_ERROR` → les lignes partielles étaient traitées → PASS possible sans contrôle complet.

**Corrections dans `infra/checks/check_isolation_lot05.sh`** (zone PV-7) :

```bash
_PV7_PY_RC=0
echo "$CP_JSON" | python3 -c "..." 2>/dev/null > "$_PV7_CHECKS" || _PV7_PY_RC=$?
# RC non-zéro OU fichier vide → injection PARSE_ERROR → FAIL
if [ "$_PV7_PY_RC" -ne 0 ] || [ ! -s "$_PV7_CHECKS" ]; then
    echo "PARSE_ERROR" > "$_PV7_CHECKS"
fi
```

Résultat :
- Python crash sans sortie → fichier vide → injection PARSE_ERROR → FAIL ✓
- Python sortie partielle + exit non-zéro → `_PV7_PY_RC != 0` → injection PARSE_ERROR → FAIL ✓
- Python succès complet → RC=0 + fichier non vide → traitement normal ✓

---

### Point 2 — PV-12 : set -e + RC analyse Python

**Problèmes** :
1. `_DOCKER_PS_OUT=$(docker ps --format '...'); _DOCKER_PS_RC=$?` : avec `set -euo pipefail`, si `docker ps` sort en erreur, le script termine AVANT `_DOCKER_PS_RC=$?` — le code retour n'est jamais capturé.
2. `... | sort -u > "$_PV12_TOKENS" || true` : si Python de l'analyse échoue, l'erreur est masquée → fichier vide → `_UNEXPECTED` vide → PASS sans analyse.

**Corrections dans `infra/checks/check_isolation_lot05.sh`** (zone PV-12) :

```bash
# Collecte : || empêche set -e de sortir, RC capturé avant la branche if
_DOCKER_PS_RC=0
_DOCKER_PS_OUT=$(docker ps --format '...') || _DOCKER_PS_RC=$?
if [ "$_DOCKER_PS_RC" -ne 0 ]; then
    PV12_RESULT="FAIL"; log_fail "..."
else
    # Analyse : RC Python capturé séparément
    _PV12_PY_RC=0
    echo "$_DOCKER_PS_OUT" | python3 -c "..." | sort -u > "$_PV12_TOKENS" || _PV12_PY_RC=$?
    if [ "$_PV12_PY_RC" -ne 0 ]; then
        rm -f "$_PV12_TOKENS"
        PV12_RESULT="FAIL"
        log_fail "PV-12 : analyse Python a échoué (code ${_PV12_PY_RC})"
    else
        # verdict normal depuis _UNEXPECTED
    fi
fi
```

Résultat :
- `docker ps --format` exit non-zéro → `_DOCKER_PS_RC` capturé via `||` → FAIL ✓
- Python analyse échoue → `_PV12_PY_RC != 0` → FAIL (sans entrer dans le verdict) ✓
- Collecte + analyse OK → verdict D-17 normal ✓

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

Passe 19 de CI-04 : vérifier que les 2 points de la passe 18 sont résolus. Rendre le verdict `DONE` si conforme.
