# Complétude de la collecte — étude F78

> Statut : ÉTUDE CLÔTURÉE (2026-12-31). Aucune modification fonctionnelle introduite.
> Acquis de F77 conservés. Mécanismes sealed-cursor et source_done préservés pour usage futur.

---

## Trois notions distinctes

### 1. Fin d'exécution du run

Le runner a envoyé toutes les requêtes HTTP et appelé `POST /api/runs/{id}/complete`.
Cela ne dit rien sur les écritures en cours : le WAF peut encore écrire ses entrées d'audit
log, et le collecteur n'a pas nécessairement tout lu.

### 2. Clôture de la collecte

Le collecteur a atteint la fin actuelle du fichier d'audit log pour ce run. Il s'agit d'une
observation filesystem : le collecteur constate qu'il n'y a plus de données à lire *à cet
instant*. Ce n'est pas une garantie que le producteur (moteur WAF) a terminé toutes ses
écritures.

Les 2 chemins de clôture dans l'implémentation :

- **Finalisation naturelle** (`cursor.finalized=True`, `collector_frozen=False`) : uniquement
  via le mécanisme sealed-cursor, lorsqu'un fichier `.sealed-cursor` est présent dans le
  répertoire du run et que la position du collecteur correspond à la position déclarée. Ce
  chemin requiert un fichier écrit par un producteur externe — il n'est pas utilisé en
  production aujourd'hui.

- **Finalisation forcée** (`cursor.finalized=True`, `collector_frozen=True`) : après expiration
  de `reconcile_seconds` (60-300 s) sans finalisation naturelle. Le collecteur considère le
  run terminé par timeout. C'est le chemin réel pour tous les runs WAF.

### 3. Complétude établie

La garantie que toutes les données produites par le run ont bien été collectées, persistées
et sont disponibles pour évaluation. Cette garantie est **plus forte** que la clôture de
collecte, et elle exige une attestation des producteurs, pas seulement une observation du
collecteur.

**Aucune perte détectée ne signifie pas aucune perte réelle.** `dropped_count=0` indique
que le collecteur n'a constaté aucune perte dans ce qu'il a lu. Des événements écrits après
la clôture, ou perdus silencieusement avant d'être lus, ne sont pas reflétés dans ce compteur.

---

## Le mécanisme sealed-cursor

### Contrat

Fichier `.sealed-cursor` dans le répertoire individuel du run. Deux formats :

**Format simple (stream vide ou position sans attestation producteur) :**
```
<cursor_string>   ou   []
```
Retourne `source_done=False`. Permet la finalisation naturelle mais sans attestation.

**Format JSON (attestation complète des 2 producteurs) :**
```json
{
  "run_id": "<run_id>",
  "cursor": "<position_json>",
  "producers": {
    "waf": {"source_done": true},
    "target": {"source_done": true}
  }
}
```
Retourne `source_done=True`. Exige la confirmation des 2 producteurs.

### Format de la position cursor

Le curseur est une représentation JSON d'un tuple filesystem :
`json.dumps((change_time_ns, filename, inode))` — position de la dernière entrée d'audit
log lue. C'est une position *filesystem*, pas un offset dans le fichier.

### Qui peut écrire le seal ?

Seul un composant qui connaît simultanément la position finale du fichier WAF (côté WAF) et
peut attester la fin des écritures target (côté target) peut écrire un seal valide avec
`source_done=True`.

- **Le runner** : ne connaît pas la position filesystem du log WAF (pas d'accès au volume).
- **Le collecteur** : connaît la position filesystem mais ne peut pas savoir si le WAF a
  terminé ses écritures — atteindre la fin actuelle du fichier n'est pas une attestation.
- **Le moteur WAF** (ModSecurity / Coraza) : écrit les logs mais n'a pas accès au répertoire
  du run ni à la notion de run.
- **L'application target** : écrit les observations target directement en DB (sans fichiers),
  donc n'a pas de position cursor à fournir.

Conclusion : aucun composant existant ne peut écrire le seal JSON complet (`source_done=True`
pour les 2 producteurs) sans modification architecturale.

### État actuel en production

Le fichier `.sealed-cursor` n'est jamais écrit. `cursor.source_done` reste `False` pour
tous les runs. `cursor.finalized=True` n'est atteint que par la finalisation forcée
(timeout + `collector_frozen=True`).

---

## Comportement actuel de _completeness() (F77)

| Condition | Résultat |
|---|---|
| `dropped_count > 0` OU `drop_reasons` non vides | `partial` |
| `collector_frozen=False` (run en cours ou non gelé) | `unknown` |
| `frozen=True`, WAF applicable, curseur audit finalisé, au moins 1 événement | `unknown` |
| `frozen=True`, WAF applicable, curseur absent ou 0 événements | `incomplete` |
| `frozen=True`, WAF non applicable, au moins 1 obs target_asgi | `unknown` |
| `frozen=True`, WAF non applicable, 0 obs target_asgi | `incomplete` |

L'état `complete` n'est jamais retourné. C'est intentionnel et correct avec l'architecture
actuelle.

---

## Risques réels dans le labo

### Écritures tardives WAF

**ModSecurity 3 (libmodsecurity3 + nginx-connector)** : la finalisation de l'audit log
est asynchrone par rapport à la réponse HTTP. La réponse est retournée au client par nginx
avant que le moteur WAF ait écrit l'entrée d'audit.

**Coraza (`SecAuditLogType Serial`)** : mode série, 1 écriture par requête, dans le
cycle WAF. Même découplage réponse / écriture d'audit.

La fenêtre entre le retour de la réponse HTTP et l'écriture effective sur disque est de
l'ordre de quelques millisecondes dans les conditions nominales du labo — c'est une
*estimation*, non une borne maximale garantie, et elle n'a pas fait l'objet d'une mesure
expérimentale documentée. Des conditions dégradées (charge I/O, flush système, contention
disque) peuvent l'allonger de façon non bornée.

En pratique, `reconcile_seconds` (60-300 s) absorbe largement cette fenêtre dans des
conditions normales. Mais aucun mécanisme ne garantit que toutes les écritures ont eu lieu
avant la clôture : une défaillance WAF entre l'envoi de la réponse HTTP et l'écriture de
l'entrée d'audit entraînerait une perte silencieuse non détectée par le collecteur.

### Pas de rotation, pas de buffer

Aucun `logrotate`, aucun `maxFileSize`/`maxBackupIndex` configuré. Risque de rotation
effectivement nul dans les conditions actuelles du labo.

### Collecteur en mode poll

Le collecteur lit les fichiers d'audit par batch périodiques. Entre 2 polls, les nouvelles
entrées sont en attente. Il n'y a pas de risque de perte (le curseur avance atomiquement),
mais il peut y avoir un délai entre l'écriture WAF et la persistance en DB.

---

## Pourquoi F78 n'a pas été implémenté

### Pour le chemin WAF

Poser `source_done=True` nécessiterait une attestation externe qu'aucun composant ne peut
fournir aujourd'hui. 2 alternatives ont été étudiées et écartées :

1. **Collecteur auto-scellant** : le collecteur écrit lui-même le seal quand il détecte un
   curseur stable. Rejeté : "atteindre la fin du fichier" ≠ "le WAF a terminé ses écritures".
   Violation de la sémantique de source_done (attestation producteur, pas inférence collecteur).

2. **Gel enrichi (source_done=True au timeout)** : poser source_done=True à l'expiration
   du timeout si la couverture target est complète. Rejeté pour la même raison : le timeout
   prouve l'écoulement du temps, pas la fin des écritures WAF.

### Pour le chemin no-WAF

La vérification de couverture est possible (tous les ScenarioResults ont leur observation
target_asgi) mais nécessite de connaître le nombre de scénarios *attendus*, pas seulement
*présents*. Ce nombre est dérivé de `Campaign.corpus_scenario_ids`, qui peut être NULL
(corpus complet non spécifié). Dans ce cas, le nombre attendu n'est pas dérivable simplement.

La valeur pédagogique ("Complète" vs "Indéterminée") a été jugée insuffisante au regard
de la complexité introduite et du risque de faux positifs.

### Verdict global

L'état `unknown` (aucune perte constatée, exhaustivité non garantie) est la réponse honnête
avec l'architecture actuelle. Le remplacer par `complete` sur des bases probabilistes
dégraderait la fiabilité sémantique de l'indicateur.

---

## Conditions pour établir la complétude à l'avenir

L'état `complete` devient atteignable si et seulement si un producteur externe écrit un
fichier `.sealed-cursor` valide avec `source_done=True` pour les 2 producteurs (waf +
target). Cela exige :

1. **Côté WAF** : un composant qui sait quand le moteur WAF a terminé toutes ses écritures
   d'audit pour un run donné — par exemple un hook post-requête natif dans le connecteur
   WAF, ou une API push du moteur.

2. **Côté target** : un mécanisme pour confirmer que toutes les observations target ont
   été persistées en DB pour ce run — par exemple un compteur de scénarios attendus stocké
   sur `RunSnapshot` ou `Run`, comparé au COUNT(ScenarioResult) effectif.

3. **Orchestration** : un composant qui reçoit les 2 attestations et écrit le seal JSON
   dans le répertoire du run. Ce composant n'existe pas dans l'architecture actuelle.

L'infrastructure `CollectorCursor.source_done`, `_read_seal()`, `poll_collector()` avec
`can_finalize`, et `reconcile_batch(source_done=True)` est **en place** et prête à être
activée. Seul manque le producteur du seal.

---

## Références

- `src/backend/infrastructure/collector_worker.py` : `_read_seal()`, `collector_tick()` (finalisation forcée lignes 90-111)
- `src/backend/infrastructure/repositories/collector_poll.py` : `poll_collector()`, `can_finalize`
- `src/backend/infrastructure/repositories/collector_repository.py` : `reconcile_batch()`
- `src/backend/services/run_evaluation.py` : `_completeness()` (sémantique F77)
- `src/backend/infrastructure/db/models.py` : `CollectorCursor.source_done`, `Run.collector_frozen`
- `WAF-Playground-Specifications/docs/governance/DECISIONS.md` : D-42 (table collector_cursors), D-46 (ETag complétude)
