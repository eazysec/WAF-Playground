# ANO-RLB-02 — Rollback ne supprime pas les fichiers override watcher

**Ticket** : F97 (qualification complémentaire F95)
**Sévérité** : Fonctionnelle (rollback incomplet : z-93-custom.conf et z-95-audit.conf persistaient)
**Statut** : CORRIGÉ — commit `4a11447`

---

## Symptôme observé

Après un `POST /api/waf/rollback`, le fichier `z-93-custom.conf` restait présent dans le conteneur
ModSecurity avec la règle custom_fragment précédente. Le WAF continuait à appliquer la règle custom
même après rollback.

Même constat pour `z-95-audit.conf` (audit_engine) : le fichier persistait après rollback vers un
état sans `audit_engine`.

## Cause racine

Le watcher a un comportement **idempotent** pour les champs `custom_fragment` et `audit_engine` :

```sh
# Si custom_fragment n'est PAS dans config-request.json → z-93-custom.conf inchangé
if [ "$has_custom_fragment" -gt 0 ]; then
    # Champ présent ET vide → supprimer z-93-custom.conf
    # Champ présent ET non vide → écrire z-93-custom.conf
fi
# Absence du champ → z-93-custom.conf laissé tel quel
```

Le backend, lors d'un rollback, écrivait dans `config-request.json` uniquement les paramètres
présents dans le snapshot "before" (`restored_to`). Le snapshot "before" ne contenait pas
`custom_fragment` → le champ était absent → le watcher laissait `z-93-custom.conf` en place.

## Correction (waf_config.py rollback)

Le rollback passe maintenant `custom_fragment: ""` et `audit_engine: ""` explicitement quand
ces champs ne sont pas dans le snapshot "before" :

```python
_CLEARABLE = {"custom_fragment": "", "audit_engine": ""}
for field, empty_val in _CLEARABLE.items():
    if field not in rollback_params:
        rollback_params[field] = empty_val
```

Le watcher (modsec + coraza) a été mis à jour pour gérer `audit_engine: ""` comme suppression
de `z-95-audit.conf`, sur le même modèle que `custom_fragment: ""` (commit `be8d9f9`).

## Effet de bord découvert

Un `custom_fragment` avec des actions non quottées (`id:99999,...` au lieu de `"id:99999,..."`)
corrompt l'état du parseur ModSecurity et fait échouer le chargement de **tous** les fichiers
d'override suivants (z-95, z-96, etc.) par effet de cascade. La syntaxe correcte pour une règle
ModSecurity dans un custom_fragment est :

```
SecRule REQUEST_URI "@beginsWith /path" "id:99999,phase:1,deny,status:418"
```

## Comportement résiduel connu

`SecAuditEngine On` dans `z-95-audit.conf` échoue au reload nginx avec ModSecurity v3.0.13
(erreur "Expecting an action"). `SecAuditEngine Off` et `SecAuditEngine RelevantOnly`
fonctionnent correctement. Ce comportement est une limite du moteur, documentée dans
`docs/architecture/COLLECTION-COMPLETENESS.md`.
