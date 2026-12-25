# Handoff Claude → Codex — LOT-05 CI-04 passe 15

**Date** : 2026-12-14
**Branche** : `lot-05`
**Commit** : `df3a4a4`
**Auteur** : Claude Code (Sonnet 4.6)

---

## Corrections appliquées (2 points de la passe 14)

### Point 1 — PV-7 : snapshot incomplet + objets imbriqués + booléens

**Problèmes** :
1. Snapshot `{}` → PASS (pas de vérification des champs requis).
2. Objets imbriqués ignorés (seuls les scalaires de premier niveau étaient traités).
3. Booléens ignorés (`and not isinstance(v, bool)` les excluait).
4. `fixtures_hash` optionnel → skippé si absent.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (zone PV-7, refactorisé en un seul bloc) :

```python
def flatten(obj, prefix):
    for k, v in obj.items():
        key = prefix + '_' + k.upper().replace('-', '_').replace('.', '_')
        if isinstance(v, dict):
            yield from flatten(v, key)        # objets imbriqués aplatis
        elif isinstance(v, bool):
            yield key, 'true' if v else 'false'  # booléens convertis
        elif isinstance(v, (str, int, float)) and str(v) != '':
            yield key, str(v)

# Champs requis : target_mode et fixtures_hash (pas de fallback vers le checkpoint)
for req in ['target_mode', 'fixtures_hash']:
    if req not in snap or str(snap.get(req, '')).strip() == '':
        print(f'REQUIRED_MISSING:{req}')       # → FAIL dans le script
```

Flux de décision dans la boucle bash (case) :
- `REQUIRED_MISSING:<champ>` → `PV7_FAIL_REASONS += "; snapshot incomplet : champ requis absent '...'"`.
- `FIXTURES_HASH:<hash>` → vérification `sha256sum` dans le conteneur.
- `WAF_TARGET_<KEY>=<val>` → comparaison avec env du conteneur.

Résultat :
- `{}` → `REQUIRED_MISSING:target_mode` + `REQUIRED_MISSING:fixtures_hash` → FAIL ✓
- `{"modules": {"x": {"level": "1"}}}` → `WAF_TARGET_MODULES_X_LEVEL=1` vérifié ✓
- `{"enabled": true}` → `WAF_TARGET_ENABLED=true` vérifié ✓
- `fixtures_hash` toujours requis (FAIL si absent du snapshot) ✓

---

### Point 2 — PV-12 : tuple complet (service + protocole + port conteneur)

**Problème** : seule la liaison hôte (IP:PORT ou IP:PORT-RANGE) était retenue. Une publication UDP vers le port conteneur 8001 avec l'adresse et le port hôte corrects (`${VM_IP}:443->8001/udp`) passait inaperçue.

**Correction dans `infra/checks/check_isolation_lot05.sh`** (zone PV-12) :

Entrée autorisée (D-17) : `${VM_IP}:${FRONTEND_PORT}->${FRONTEND_PORT}/tcp` (tuple complet).

```bash
_D17_OK="${VM_IP}:${FRONTEND_PORT}->${FRONTEND_PORT}/tcp"
printf '%s\n' $(echo "$_DOCKER_PS_OUT" | tr ',' '\n') \
    | grep -E "^(${VM_IP}|0\.0\.0\.0|\[::\]|::):[0-9]" \
    | sort -u > "$_PV12_TOKENS"
while IFS= read -r _TOKEN; do
    if [ "$_TOKEN" != "${_D17_OK}" ]; then _UNEXPECTED+="$_TOKEN "; fi
done < "$_PV12_TOKENS"
```

Résultat :
- `${VM_IP}:443->443/tcp` = `_D17_OK` → autorisé ✓
- `${VM_IP}:443->8001/udp` ≠ `_D17_OK` → FAIL ✓ (protocole UDP, port conteneur 8001)
- `0.0.0.0:443->443/tcp` ≠ `_D17_OK` → FAIL ✓ (wildcard IPv4, D-17 : jamais 0.0.0.0)
- `0.0.0.0:443-444->443-444/tcp` ≠ `_D17_OK` → FAIL ✓ (plage)

---

## Tests

37 PASS inchangés (les checks PV-7/PV-12 sont exécutés par le shell script externe, non couverts par les tests unitaires Python).

---

## Bloquants inchangés

| ID | Description | Raison |
|----|-------------|--------|
| C-05 | Accord humain CPU/RAM | Exige mesure sur VM réelle |
| D-37 | TLS frontier arbitrage | Décision d'architecture en attente |

---

## Demande à Codex

Passe 15 de CI-04 : vérifier que les 2 points de la passe 14 sont résolus. Rendre le verdict `DONE` si conforme.
