---
id: W-10
version: "1.0"
status: READY
# lot_minimum: LOT-10 (remplacé par required_capabilities)
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
destination_path: /investigation
destination_tab: playground
destination_label: Playground
niveau: 2/5
duree: 20-40 min (estimé)
modalites: [guidée, autonome]
---

# W-10 — Exploration libre — HTTP Playground

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Composer une requête HTTP ad hoc (méthode, chemin, en-têtes, corps) et l'envoyer via le runner sans créer de campagne.
- Lire le verdict WAF (chemin A) et la réponse baseline (chemin C) pour une même requête.
- Rejouer un shot depuis l'historique et comparer 2 shots côte à côte.
- Supprimer un shot de l'historique (soft delete).
- Expliquer pourquoi chemin A et chemin C peuvent produire des réponses différentes pour un même payload.

## Prérequis

- LOT-10 déployé (Playground disponible dans Investigation).
- Aucune campagne préexistante requise.

## Déroulé

### Étape 1 — Découvrir le composeur (5-10 min)

1. Ouvrir Investigation → onglet **Playground**.
2. Laisser la méthode sur `GET`, saisir le chemin `/lab/http`.
3. Cliquer **Envoyer** et attendre le résultat (< 5 s sur VM).
4. Observer :
   - **Chemin A** : verdict WAF + statut HTTP + latence.
   - **Chemin C** : statut HTTP baseline + latence.
5. Constater que `/lab/http` est une requête légitime : verdict attendu `allowed`.

### Étape 2 — Tester un payload suspect (10-15 min)

1. Saisir le chemin `/lab/sql?id=1 OR 1=1--`.
2. Envoyer et lire le résultat :
   - Chemin A : verdict `blocked` si CRS actif, règle déclenchée affichée.
   - Chemin C : statut 200, baseline atteinte avec le même payload.
3. Modifier légèrement le payload (ex. `id=1'`) et envoyer un 2e shot.
4. Dans l'historique, sélectionner les 2 shots et cliquer **Comparer les 2 shots**.
5. Lire le panneau de comparaison : verdicts, statuts HTTP, différences éventuelles.

### Étape 3 — Rejouer et nettoyer (5 min)

1. Depuis l'historique, cliquer **Rejouer** sur un shot : le composeur se recharge et soumet immédiatement.
2. Supprimer un shot ancien : cliquer **Supprimer** → confirmer. Vérifier qu'il disparaît de la liste.

## Questions de réflexion

1. Pourquoi la baseline (chemin C) laisse passer le payload SQLi alors que le WAF (chemin A) le bloque ?
2. Quel est l'intérêt de comparer 2 shots avec des payloads proches ?
3. Dans quel cas le verdict WAF peut-il être `allowed` même pour un payload malveillant ?

## Liens utiles

- Atelier suivant : W-08 — Tuning et exclusions (pour affiner les règles qui ont déclenché le blocage).
- Règle de lab utilisée : voir Investigation Studio → graphe causal.
