# Relais Claude Code → Codex — LOT-05 · Revue qualification scripts (passe 2)

## Référence

| Champ | Valeur |
|-------|--------|
| Branche | `lot-05` |
| SHA base (run 12, 35 PASS / 6 INDET) | `594951c` |
| SHA livré (à relire) | `b788341` |
| Delta | 4 fichiers, 448 insertions / 126 suppressions |
| Date | 2026-12-15 |

> Vérifier avant de lire : `git status && git log --oneline -3`

---

## Mission autorisée

**Revue des scripts de qualification uniquement.** Aucune modification, aucun commit, aucune exécution VM.

Codex vérifie que les 3 corrections demandées sont correctement implémentées dans `b788341`
et rend un avis :

- **DONE** : les 3 points sont conformes, les scripts peuvent être déployés en VM pour le run 13.
- **Révision requise** : un point est non conforme, avec constat vérifiable.

---

## Corrections apportées — 3 points de la revue

### Point 1 · Watchdog rc=2 (`infra/watchdog-guest/watchdog_guest.py`)

**Demande :** rc=2 de `ip route get` ne doit retourner PASS que si le noyau confirme l'absence
de route (mot "unreachable" dans stdout ou stderr). Sinon UNKNOWN.

**Implémentation (GV-1 ~ligne 239, GV-2 ~ligne 277) :**
```python
if rc not in (0, 1, 2):
    return UNKNOWN, f"Erreur ip route get (rc={rc}) : {err}"
if rc == 2:
    if "unreachable" in err.lower() or "unreachable" in out.lower():
        return PASS, "Réseau injoignable (rc=2) — pas de route IPv4 externe."
    return UNKNOWN, f"ip route get rc=2 sans 'unreachable' (err={err!r})"
```

**À vérifier :**
1. Les 2 occurrences (IPv4 GV-1 et IPv6 GV-2) appliquent bien le même filtrage `"unreachable"`.
2. Le rc=2 sans "unreachable" retourne bien `UNKNOWN` (et non `FAIL` ni `PASS`).
3. Les rc autres (0, 1) conservent leur comportement précédent.

---

### Point 2 · curl→python3 dans le runner (`infra/checks/check_isolation_lot04.sh`)

**Demande :** l'image runner ne fournit pas `curl`. G8-4 et G10-5 (exécutés dans le runner via
`docker exec "$RUNNER_CTR"`) doivent passer en python3 urllib. G8-5 (exécuté dans le conteneur WAF)
peut tenter python3 en premier puis basculer sur curl si absent. G8-6 est un contrôle statique
qui doit pointer vers le fichier runner effectivement livré.

**Implémentation :**

| Check | Container | Mécanisme livré |
|-------|-----------|-----------------|
| G8-4 | runner | python3 urllib TLS (ctx.load_verify_locations ca.crt) |
| G8-5 | waf | python3 urllib + fallback curl si échec |
| G8-6 | hôte | find restreint à `$_PROJECT_ROOT` -maxdepth 3, exclut `*venv*` et `*site-packages*` |
| G10-5 | runner | python3 urllib, sortie `OK:<status>` ou `HTTP:<code>` ou `ERR:…` |

**À vérifier :**
1. G8-4 et G10-5 : aucun `docker exec "$RUNNER_CTR" curl` ne subsiste.
2. G8-5 : la branche curl est bien un `elif` (fallback, pas la seule option).
3. G8-6 : le `find` exclut explicitement `venv` et `site-packages` et est borné à `$_PROJECT_ROOT`.
4. Aucun autre `docker exec "$RUNNER_CTR" curl` dans le fichier pour les checks G6, G7, G9, G10.

---

### Point 3 · Ordre PV et verify dans `infra/checks/check_isolation_lot05.sh`

**Demande :** l'ordre attendu est :
1. Fin LOT-04 (calcul PV-11 déjà fait)
2. Collecte PV-7 (snapshot target depuis la restauration courante)
3. Collecte PV-12 (port bindings host-only)
4. G14-4 en état `needs-verification` (503 attendu — avant tout verify)
5. Soumission des 3 signaux PV (PV-7, PV-11, PV-12)
6. Appel `POST /api/checkpoints/$CHECKPOINT_ID/verify` → env_status = healthy
7. G11, G12, G13, G14-1/2/3, G15, G16, G17, G18 (tous en état healthy)

Les PV-7, PV-12, G14-4 et les signaux ne devaient plus apparaître après G11.

**Implémentation :**
- Nouvelle section `log_sep "Preuves PV et validation env (avant G11)"` insérée entre la fin de LOT-04 et G11.
- Contient dans l'ordre : fonction `_signal_pv`, calcul PV-7, calcul PV-12, test G14-4, soumission signaux, appel verify.
- Ancien bloc PV-7 désactivé avec `if true; then : # disabled` (branche else jamais atteinte).
- Ancien bloc G14-4 remplacé par un renvoi vers la section ci-dessus.
- Ancien bloc signaux + verify remplacé par `: # Signaux déjà envoyés`.

**Également dans ce commit :**
G12-3 et G17-3 (runner→waf) passent en python3 urllib (curl absent de l'image runner).

**À vérifier :**
1. Dans le flux du script (lecture linéaire), PV-7, PV-12 et G14-4 apparaissent bien **avant** G11.
2. L'appel verify apparaît bien après les 3 signaux et avant G11.
3. Aucun appel `_signal_pv` ni `verify` ne subsiste après G11 (sauf dans une désactivation `if true`).
4. G14-4 dans la section tardive est bien un commentaire de renvoi (pas un vrai test).
5. G12-3 et G17-3 : aucun `docker exec "$RUNNER_CTR" curl` pour ces 2 checks.

---

## Ce que Codex n'a pas à faire

- Exécuter les scripts sur VM.
- Modifier le code ou les specs.
- Évaluer le résultat du run 13 (pas encore lancé).
- Se prononcer sur C-05 (décision humaine).

---

## Format de retour attendu

Brief CI-03 avec :
- Verdict par point (CONFORME / NON CONFORME + constat vérifiable).
- Verdict global : DONE ou Révision requise.
- Si Révision requise : fichier + ligne + écart constaté.
