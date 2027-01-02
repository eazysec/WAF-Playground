# ANO-RLB-01 — Désynchronisation isActive entre DB et moteur réel

**Ticket** : F97 (qualification complémentaire F95)
**Sévérité** : Fonctionnelle (affichage UI incorrect, pas d'erreur opérationnelle)
**Statut** : CORRIGÉ — commit `be8d9f9` + `4a11447`

---

## Symptôme observé

`GET /api/adapters` retournait `Coraza CRS : isActive=true`, `ModSecurity : isActive=false`.
Mais `GET /api/waf/config/effective` retournait `product_version: "3.0.12"` (ModSecurity v3.0.12).
Le conteneur actif était `waf-waf` (`waf-playground-modsecurity:lot-14`).

L'interface Adapters et le Rule Lab affichaient donc "Coraza" comme moteur actif, alors que
les Apply/Rollback s'exécutaient sur ModSecurity.

## Cause racine

Lors d'une session de qualification précédente, un `POST /api/adapters/switch_request` avait
été enregistré en DB (Coraza `isActive=true`) mais le conteneur Coraza n'a jamais démarré
(ou a été arrêté sans confirmation via `/api/adapters/activate`). La DB d'état adapters et
l'état réel du conteneur WAF se sont désynchronisés.

Il n'existait aucun mécanisme de réconciliation automatique entre la DB et le moteur actif.

## Correction

2 corrections complémentaires :

### 1. engine-state.json (watcher → volume waf-ack-rw → backend)

Le watcher WAF (`modsec-watcher.sh`, `coraza-watcher.sh`) écrit au démarrage du conteneur :

```json
{"adapter_type":"modsecurity-nginx-crs","started_at":"2026-12-27T12:38:45Z"}
```

Ce fichier est écrit sur le volume `waf-ack-rw` (partagé backend ↔ watcher en lecture seule côté backend).

### 2. Réconciliation isActive au démarrage backend (main.py lifespan)

Lors du démarrage du backend FastAPI, le lifespan lit `engine-state.json` et appelle
`activate_by_type()` pour aligner la DB sur le moteur réellement actif.

**Normalisation nécessaire** : le watcher écrit `modsecurity-nginx-crs` ou `coraza-nginx-crs`,
mais la DB stocke `modsecurity-crs` et `coraza-crs`. La normalisation `_ENGINE_TO_DB` dans
`main.py` fait le mapping.

```python
_ENGINE_TO_DB = {
    "modsecurity-nginx-crs": "modsecurity-crs",
    "coraza-nginx-crs": "coraza-crs",
}
```

### 3. POST /activate avec vérification engine-state.json (adapters.py)

L'endpoint `POST /api/adapters/activate` vérifie maintenant que `engine-state.json` confirme
le type du moteur demandé. Codes retour :
- 503 si `engine-state.json` absent
- 409 si `adapter_type` divergent (moteur différent de ce qui est demandé)
- 204 si cohérent

## Impact sur W-08

Non bloquant pour W-08 : la qualification W-08 (cycle Apply/Rollback) s'appuie sur
les logs docker et `GET /api/waf/config/effective` qui lisent l'état réel du conteneur
ModSecurity, indépendamment de l'état DB `isActive`.
