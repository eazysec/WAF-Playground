# Plan de correction H-3 — PASS-PROXY → INDÉTERMINÉ

**Statut :** IMPLÉMENTÉ — 12/12/2026. 7/7 tests GREEN. Preuve : `docs/preuves/T-00-H3-correction-20261212.txt`.
**Date :** 12/12/2026
**Référence :** SEC-006, ST-03, `docs/preuves/T-00-H3-diagnostic-20261212.txt`
**Ce document est lisible par tous les agents. La mise en œuvre nécessite un accord explicite.**

---

## 1. Rappel de la cause racine

Dans `infra/checks/check_isolation_host.sh`, la branche PASS-PROXY (L126-128) :

```bash
elif [[ -f "$NFT_CONF" ]]; then
    echo "[PASS-PROXY] H-3 | Fichier ${NFT_CONF} présent (nft requiert root — relancer en sudo pour vérification directe)"
fi
```

Problème : `echo` seulement, sans `log_fail`, sans `FAIL=1`, sans `exit 2`.
Résultat : exit 0 retourné. Les consommateurs vérifiant seulement le code retour traitent PASS-PROXY comme PASS.

---

## 2. Correction proposée (non implémentée)

**Fichier :** `infra/checks/check_isolation_host.sh`
**Ligne concernée :** L126-128

### Avant (état actuel)

```bash
elif [[ -f "$NFT_CONF" ]]; then
    # Niveau 2 : fichier de config présent — proxy acceptable, noter la limitation
    echo "[PASS-PROXY] H-3 | Fichier ${NFT_CONF} présent (nft requiert root — relancer en sudo pour vérification directe)"
```

### Après (correction proposée)

```bash
elif [[ -f "$NFT_CONF" ]]; then
    # Niveau 2 : fichier présent mais règles effectives non vérifiables — INDÉTERMINÉ
    echo "[INDÉTERMINÉ] H-3 | Fichier ${NFT_CONF} présent mais règles effectives non vérifiables (nft requiert root). Relancer avec sudo." >&2
    FAIL=2
```

**Et dans le bloc de résultat final (L143-148), adapter la sortie :**

```bash
# --- Résultat final ---
if [[ $FAIL -eq 0 ]]; then
    echo "[OK] Tous les contrôles d'isolation hôte sont PASS."
    exit 0
elif [[ $FAIL -eq 2 ]]; then
    echo "[INDÉTERMINÉ] Au moins 1 contrôle est INDÉTERMINÉ (environnement incompatible). Voir stderr." >&2
    exit 2
else
    echo "[FAIL] Au moins 1 contrôle d'isolation hôte a échoué. Voir stderr." >&2
    exit 1
fi
```

**Convention de code retour (inchangée pour 0 et 1, ajout de 2) :**
- 0 : PASS — conformité effectivement vérifiée
- 1 : FAIL — non-conformité constatée
- 2 : INDÉTERMINÉ — environnement incompatible, vérification impossible

**Note :** `FAIL=2` ne doit pas écraser `FAIL=1` si d'autres contrôles ont échoué. Si un autre contrôle a déjà mis `FAIL=1`, la priorité reste à 1. Implémenter en : `[[ $FAIL -lt 2 ]] && FAIL=2` ou équivalent selon la logique existante.

---

## 3. Audit des consommateurs

### 3.1 Consommateurs Bash/PowerShell

| Consommateur | Fichier | Lignes clés | Bug actuel | Impact après correction |
|---|---|---|---|---|
| Watchdog cyclique | `infra/checks/check_watchdog.sh` | L117-120 | `CHECK_CODE=${CHECK_CODE:-0}` → PASS-PROXY traité PASS, fail-closed non déclenché | exit 2 → `CHECK_CODE=2` → branche `else` → fail-closed déclenché. **Correct sans modification.** |
| Démarrage Debian | `infra/scripts/debian/start.sh` | L59-62 | `if ! cmd \| tee` : exit 0 → condition false → "PASS Isolation confirmée" | exit 2 → condition vraie → "FAIL Isolation non confirmée — démarrage annulé". **Correct sans modification.** |
| Installation Debian | `infra/scripts/debian/setup.sh` | L225-235 | Même patron que start.sh | Même correction automatique. **Correct sans modification.** |
| Démarrage Windows | `infra/scripts/windows/start.ps1` | L44-51 | `if ($LASTEXITCODE -ne 0)` : exit 0 → condition false → "PASS Isolation confirmée" | exit 2 → condition vraie → arrêt. **Correct sans modification.** |
| Watchdog Windows | `infra/checks/Start-Watchdog.ps1` | L85-89 | `if ($code -eq 0)` → exit 0 → "PASS", pas de fail-closed | exit 2 → condition false → branche `else` → fail-closed déclenché. **Correct sans modification.** |

**Résumé :** 5 consommateurs, tous corrigés automatiquement par le changement d'exit code (exit 2 au lieu de exit 0). Aucune modification des consommateurs requise.

### 3.2 Vérification Windows (Check-IsolationHost.ps1)

**Mécanisme différent, pas de bug équivalent.**

`infra/checks/Check-IsolationHost.ps1` pour H-3 vérifie le forwarding IP sur l'interface VirtualBox :

```powershell
$VBoxIface = Get-NetIPInterface | Where-Object { $_.InterfaceAlias -match "VirtualBox" }
if ($VBoxIface) {
    $ForwardingEnabled = $VBoxIface | Where-Object { $_.Forwarding -eq "Enabled" }
    if ($ForwardingEnabled) {
        Write-Fail "H-3" "Forwarding=Enabled sur ..."
    } else {
        Write-Pass "H-3" "Forwarding=Disabled sur toutes les interfaces VirtualBox"
    }
} else {
    Write-Skip "H-3" "Aucune interface VirtualBox détectée"
}
```

Pas de PASS-PROXY, pas de fallback sur un fichier de configuration. Aucune correction nécessaire.

### 3.3 Tests Python existants

Grep effectué sur `src/` et `tests/` : aucun test Python ne consomme directement `check_isolation_host.sh`. Aucun impact.

### 3.4 CLI

Grep effectué sur l'ensemble du dépôt : aucune invocation CLI de `check_isolation_host.sh` hors des scripts audités. Aucun impact.

### 3.5 Mécanisme d'autorisation des campagnes (LOT-05, non encore créé)

**À prévoir dès la conception de LOT-05 :** le runner de campagne devra vérifier exit code 0 exclusivement. Exit 2 (INDÉTERMINÉ) devra bloquer le démarrage. Ce point est à documenter dans le README de LOT-05 avant implémentation.

---

## 4. Plan de tests RED/GREEN

7 cas à couvrir. Les tests s'exécutent en environnement de test avec les fixtures existantes (`--fixture`).

| # | Cas | Mécanisme de test | État attendu | Code retour attendu |
|---|---|---|---|---|
| T-H3-1 | Ruleset conforme | `nft list table` réussit (nft accessible, table présente) | PASS | 0 |
| T-H3-2 | Ruleset non conforme | `nft list table` réussit mais table absente | FAIL | 1 |
| T-H3-3 | Permissions insuffisantes, fichier présent | `nft` inaccessible ou retourne "Operation not permitted", `NFT_CONF` présent | INDÉTERMINÉ | 2 |
| T-H3-4 | Permissions insuffisantes, fichier absent | `nft` inaccessible ou retourne "Operation not permitted", `NFT_CONF` absent | FAIL | 1 |
| T-H3-5 | Commande nft absente, fichier présent | `nft` absent du PATH et de `/usr/sbin/`, `NFT_CONF` présent | INDÉTERMINÉ | 2 |
| T-H3-6 | Commande nft absente, fichier absent | `nft` absent du PATH et de `/usr/sbin/`, `NFT_CONF` absent | FAIL | 1 |
| T-H3-7 | Erreur inattendue de nft | `nft list table` retourne une erreur non liée aux permissions (ex. erreur noyau) | INDÉTERMINÉ | 2 |

**Note sur T-H3-3 vs T-H3-4 :** l'état actuel (avant correction) retournerait exit 0 pour T-H3-3. Après correction, exit 2. Les tests T-H3-3 et T-H3-5 constituent les cas RED actuels (ils passent actuellement avec exit 0 au lieu de 2).

**Mécanisme d'isolation pour les tests :**
- Variables d'environnement ou substitution de commandes pour simuler `nft` (wrapper/stub).
- Fichier temporaire pour simuler la présence/absence de `NFT_CONF`.
- Les tests ne modifient pas le système réel (hôte Debian ou règles nftables).

**Protocole TDD :**
1. Écrire les tests T-H3-3 et T-H3-5 → RED (exit 0 reçu, 2 attendu).
2. Appliquer la correction de la section 2.
3. Relancer → GREEN (exit 2 reçu).
4. Vérifier que T-H3-1, T-H3-2, T-H3-4, T-H3-6, T-H3-7 restent GREEN.

---

## 5. Contraintes et points d'attention

**Ne pas modifier** les fichiers de règles nftables, les protections réseau, ni les scripts Watchdog hors check_isolation_host.sh.

**Rétrocompatibilité :** exit 2 est un nouveau code retour. Vérifier qu'aucun script externe non audité ne teste `$? -eq 0` pour prendre une décision métier. L'audit de la section 3 couvre l'ensemble du dépôt au 12/12/2026.

**Mode fixture :** le mode fixture (`--fixture`) retourne `[SKIP]` pour H-3 et ne modifie pas `$FAIL`. Ce comportement est conservé.

**Mode sudo :** si le script est relancé avec sudo, `nft list table` réussit → branche PASS réelle → exit 0. La correction ne touche pas cette branche.

---

## 6. Autorisation requise

Avant toute implémentation :
1. Accord explicite de l'utilisateur sur le texte exact de la section 2.
2. Accord sur le mécanisme de test (fixtures, stubs shell).
3. Lot cible identifié pour la mise en œuvre (LOT-03 ou chantier séparé).

**Ce document est CLÔTURÉ. La correction a été implémentée et qualifiée. Voir preuve `T-00-H3-correction-20261212.txt`.**
