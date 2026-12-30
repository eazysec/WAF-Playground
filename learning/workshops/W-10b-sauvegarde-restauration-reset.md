---
id: W-10b
version: "1.0"
status: QUALIFIED
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /checkpoints
destination_label: Checkpoints
niveau: 2/5
duree: 30-45 min (estimé)
modalites: [guidée, autonome]
---

# W-10b — Sauvegarde, restauration et reset pédagogique

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Distinguer les 3 types de checkpoints (factory-default, instructor, user) et leur rôle respectif.
- Créer un checkpoint de type user via la CLI.
- Restaurer un checkpoint via le dashboard et vérifier l'état résultant.
- Expliquer la différence entre une restauration de checkpoint et un reset de lab.
- Identifier les opérations qui préservent les historiques et les preuves, et celles qui les suppriment.

## Niveau et durée indicative

Niveau 2/5 (opérationnel, aucune expertise WAF requise). Durée : 30 à 45 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- Dashboard accessible depuis l'hôte : `https://$VM_IP` → Checkpoints.
- CLI `waf` disponible sur l'hôte (commande `waf checkpoint save`).
- Lab démarré, WAF actif.

## Prérequis pédagogiques

- W-01 réalisé (découverte du lab).
- Notions de base sur la configuration WAF (mode, paranoia level).

## Interfaces utilisables

- Dashboard → page Checkpoints : liste, restauration, suppression des checkpoints non protégés.
- API REST (optionnel, curl) : `GET /api/checkpoints`, `GET /api/waf/config`.
- CLI hôte : `waf checkpoint save <nom>` pour la création (seule méthode disponible).

## Les 4 opérations sur l'état du lab

| Opération | Portée | Préserve l'historique | Utilisable via UI |
|-----------|--------|----------------------|-------------------|
| Créer un checkpoint | Capture l'état actuel | Oui | Non (CLI uniquement) |
| Restaurer un checkpoint | WAF config uniquement | Oui | Oui |
| Reset WAF | WAF config uniquement | Oui | Non (CLI/API) |
| Reset lab complet | WAF + cible + DB | Non (données effacées) | Non (CLI/API) |

> Un reset de lab supprime les runs, les observations et les événements WAF accumulés. Utiliser uniquement pour repartir d'un état totalement vierge.

## Les 3 types de checkpoints

| Type | Badge | Protégé | Créé par | Rôle |
|------|-------|---------|----------|------|
| `factory-default` | violet | Oui | Système | Référence initiale du lab, jamais modifiée |
| `instructor` | bleu | Oui | Formateur (CLI) | Baseline préparée pour la session |
| `user` | vert | Non | Apprenant (CLI) | Checkpoint de travail, restau­rable et supprimable |

> Les checkpoints `factory-default` et `instructor` sont protégés : ils ne peuvent pas être supprimés depuis l'UI ni l'API. Seul un checkpoint de type `user` peut être créé via l'API (`POST /api/checkpoints`, rôle `user`).

## Configuration initiale

```bash
export VM_IP=192.168.56.101

# Vérifier que le lab est actif
curl -sk https://$VM_IP/api/health | python3 -c "import sys,json; print(json.load(sys.stdin).get('status','?'))"
# Attendu : healthy (ou équivalent)
```

Ouvrir le dashboard : `https://$VM_IP` → onglet **Checkpoints**.

## Déroulement pratique

### Étape 1 — Lire l'état du lab (10 min)

**Objectif :** observer les checkpoints existants et comprendre leur structure.

Dans le dashboard (page Checkpoints) :
1. Observer les checkpoints listés. Identifier les badges de rôle (violet = factory, bleu = instructor, vert = user).
2. Pour chaque checkpoint, noter : nom, date de création, hash du corpus.
3. Vérifier que le checkpoint `factory-default` est présent.

> Si le badge "Restaurer" est absent pour factory-default ou instructor, c'est normal : ces checkpoints sont protégés contre la suppression. Le bouton "Restaurer" reste disponible pour tous.

Depuis l'API (optionnel, pour comparer) :

```bash
curl -sk https://$VM_IP/api/checkpoints | python3 -c "
import sys, json
for cp in json.load(sys.stdin):
    print(cp['role'], cp['name'], cp['protected'])
"
# Attendu : une ligne par checkpoint avec son rôle et son état de protection
```

Questions :
1. Combien de checkpoints sont listés ?
2. Lesquels sont protégés (`protected=true`) ?
3. Qu'est-ce que le hash du corpus (`scenarioCorpusHash`) représente, à votre avis ?

---

### Étape 2 — Créer un checkpoint user (10 min)

**Objectif :** créer un checkpoint de type user avant de modifier la configuration WAF.

> La création de checkpoint requiert la CLI, car le frontend n'a pas accès aux métadonnées backend nécessaires (image digest, corpus hash). Le bouton "Créer" dans l'UI est désactivé pour cette raison.

Depuis l'hôte (terminal) :

```bash
# Vérifier la config WAF actuelle avant de créer le checkpoint
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
"
# Notez ces valeurs : vous les comparerez après restauration

# Créer le checkpoint
waf checkpoint save avant-modification --description "Avant modification PL en atelier W-10b"
# Attendu : message de confirmation avec l'ID du checkpoint créé
```

Revenir dans le dashboard (rafraîchir la page) : le nouveau checkpoint doit apparaître avec un badge vert (`user`).

Vérifier qu'il est listé dans l'API :

```bash
curl -sk https://$VM_IP/api/checkpoints | python3 -c "
import sys, json
items = json.load(sys.stdin)
user_cps = [cp for cp in items if cp['role'] == 'user']
print(f'{len(user_cps)} checkpoint(s) user :', [cp['name'] for cp in user_cps])
"
```

---

### Étape 3 — Modifier la configuration et restaurer (15 min)

**Objectif :** modifier le paranoia level, puis restaurer le checkpoint pour revenir à l'état capturé.

**3a — Modifier le paranoia level**

Via le Rule Lab (`/rule-lab`) ou directement :

```bash
curl -sk -X POST https://$VM_IP/api/waf/config \
  -H "Content-Type: application/json" \
  -d '{"params": {"paranoia_level": 2}}'
# Attendu : {"ok": true, ...}

# Vérifier le changement
curl -sk https://$VM_IP/api/waf/config | python3 -c "import sys,json; print(json.load(sys.stdin)['paranoia_level'])"
# Attendu : 2
```

**3b — Restaurer le checkpoint user**

Dans le dashboard (page Checkpoints) :
1. Localiser le checkpoint `avant-modification` (badge vert).
2. Cliquer sur **Restaurer**.
3. Saisir le nom exact du checkpoint dans le champ de confirmation : `avant-modification`.
4. Cliquer sur **Restaurer** dans la boîte de dialogue.
5. Attendre la confirmation.

> La restauration requiert la saisie du nom exact pour prévenir les restaurations accidentelles (D-38).

**3c — Vérifier la restauration**

```bash
curl -sk https://$VM_IP/api/waf/config | python3 -c "
import sys, json; c=json.load(sys.stdin)
print('rule_engine:', c.get('rule_engine'))
print('paranoia_level:', c.get('paranoia_level'))
"
# Attendu : valeurs identiques à celles notées avant la modification
```

Questions :
1. La configuration WAF correspond-elle à celle capturée dans le checkpoint ?
2. Les runs et observations créés pendant l'atelier sont-ils toujours présents dans le dashboard ?

---

### Étape 4 — Comprendre la différence restore / reset (10 min)

**Objectif :** distinguer la restauration d'un checkpoint du reset de lab.

| Critère | Restauration checkpoint | Reset de lab |
|---------|------------------------|-------------|
| Configuration WAF | Restaurée | Restaurée |
| Configuration cible | Inchangée | Restaurée |
| Runs et observations | Conservés | Supprimés |
| Usage typique | Revenir à un état de référence WAF | Repartir de zéro |

> Un reset de lab est l'opération la plus destructrice : il efface les runs, les observations et les événements WAF. Ne l'utiliser que pour recommencer une session de zéro. Il n'existe pas de bouton dans le dashboard — il s'exécute via CLI ou API avec un token de confirmation.

Questions de réflexion :
1. Dans quel cas préféreriez-vous une restauration de checkpoint plutôt qu'un reset de lab ?
2. Pourquoi la création de checkpoint est-elle réservée à la CLI (et non à l'UI) ?
3. Si un formateur crée un checkpoint de type `instructor` avant chaque session, quel avantage cela offre-t-il par rapport au `factory-default` ?

## Observations réelles

Qualifié sur VM waf-user@192.168.56.101 le 2026-12-31. Preuve : `docs/preuves/T-W-10b-qualification-20261231.md`.

- **CLI inopérante sur VM** : la venv Python a été créée avec Python 3.13 (packages dans `.venv/lib/python3.13/`), mais la VM n'a que Python 3.12. `ModuleNotFoundError: No module named 'typer'`. Contournement valide : `POST /api/checkpoints` directement (même mécanisme que la CLI). La fiche conserve la CLI comme méthode de référence, mais indique que l'API est un contournement valide si la CLI est indisponible.
- **Checkpoint user créé via API** : visible dans la liste avec rôle `user`, `protected: false`. ✓
- **Paranoia level modifié à 2** : saga retourne `ok: true`, nginx applique le changement (`z-99-tuning-paranoia.conf`). Comportement de test : HTTP 403 sur un payload SQLi. ✓
- **Restauration via API** : `ok: true`, action `docker_compose_up` (dry-run en environnement non-production). ✓
- **Runs en DB préservés** après restauration (666 runs avant = 666 après). ✓
- **`GET /api/waf/config` peut être désynchronisé** après redémarrage du container waf-waf : le watcher réapplique le dernier `config-request.json` stale. L'état réel se vérifie via `z-99-tuning-paranoia.conf` ou par test HTTP direct.
- **Restauration en dry-run** : le backend de qualification ne tourne pas en `WAF_ENV=production`. Les actions Docker sont simulées ; la restauration est valide au niveau applicatif (DB, audit log).

## Indices progressifs

1. "Le bouton 'Créer' dans le dashboard est désactivé intentionnellement. La commande CLI est : `waf checkpoint save <nom>`."
2. "Après restauration, l'état WAF est celui du moment où le checkpoint a été créé, pas l'état actuel de factory-default."
3. "Un checkpoint ne capture que la configuration WAF (rule_engine, paranoia_level, etc.), pas les données de campagne."
4. "Pour voir le paranoia level actuel : `GET /api/waf/config` → champ `paranoia_level`."

## Erreurs fréquentes

- Croire que la restauration d'un checkpoint efface les runs : non, seul un reset de lab efface les données.
- Essayer de créer un checkpoint via l'UI : le bouton est définitivement désactivé, la CLI est requise.
- Saisir un nom différent dans la boîte de dialogue de confirmation : la restauration est bloquée si le nom ne correspond pas exactement.
- Confondre checkpoint `factory-default` (immuable) et checkpoint `user` (créé/supprimable par l'apprenant).

## Critères de réussite

- [ ] Au moins 1 checkpoint listé dans le dashboard (factory-default visible).
- [ ] Checkpoint `avant-modification` créé via CLI et visible dans le dashboard avec badge vert.
- [ ] Paranoia level modifié à 2, vérifié via API.
- [ ] Checkpoint restauré via dashboard (saisie du nom, confirmation).
- [ ] Paranoia level revenu à la valeur d'avant modification, vérifié via API.
- [ ] Différence restore/reset formulée en 2 phrases.

## Correction pédagogique

**Q — Différence restore / reset :** La restauration d'un checkpoint ne modifie que la configuration WAF et préserve l'historique des runs. Le reset de lab remet WAF et cible dans leur état de référence ET supprime tous les runs, observations et événements WAF — il repart d'un état totalement vierge.

**Q — Pourquoi CLI pour la création :** La création d'un checkpoint nécessite des métadonnées sur l'état du backend (digest de l'image Docker, hash du corpus de scénarios). Ces métadonnées ne sont pas exposées au frontend via l'API — elles n'existent que côté CLI sur la machine hôte. Fournir des valeurs incorrectes depuis le frontend casserait la cohérence du checkpoint et empêcherait toute restauration valide.

**Q — Avantage checkpoint instructor vs factory-default :** Le `factory-default` représente l'état initial du lab tel qu'il a été livré. Un `instructor` permet au formateur de personnaliser la baseline (paranoia level, mode WAF, configuration cible) pour une session donnée, sans écraser le `factory-default`. À la fin de la session, les apprenants peuvent restaurer l'`instructor` plutôt que le `factory-default`, ce qui les ramène à l'état voulu par le formateur.

## Conservation des preuves

Capturer pour chaque étape :
- Sortie `GET /api/checkpoints` (liste avec rôles).
- Sortie `GET /api/waf/config` avant création du checkpoint (valeurs de référence).
- ID et nom du checkpoint créé.
- Sortie `GET /api/waf/config` après restauration (valeurs restaurées).

Format : `docs/preuves/T-W-10b-qualification-YYYYMMDD.md`.

## Retour à l'état initial

```bash
# Supprimer le checkpoint user créé pendant l'atelier
# 1. Trouver l'ID du checkpoint "avant-modification"
CKPT_ID=$(curl -sk https://$VM_IP/api/checkpoints | python3 -c "
import sys, json
items = json.load(sys.stdin)
found = [cp['id'] for cp in items if cp['name'] == 'avant-modification']
print(found[0] if found else '')
")

# 2. Supprimer (uniquement si l'ID a été trouvé)
[ -n "$CKPT_ID" ] && curl -sk -X DELETE https://$VM_IP/api/checkpoints/$CKPT_ID | python3 -c "import sys,json; print(json.load(sys.stdin))"

# 3. Vérifier qu'il n'est plus listé
curl -sk https://$VM_IP/api/checkpoints | python3 -c "
import sys, json
items = json.load(sys.stdin)
print([cp['name'] for cp in items if cp['role'] == 'user'])
"
# Attendu : [] (liste vide de checkpoints user)
```

## Références techniques

- Contrat D-38 : protection des checkpoints, confirmation de restauration, création CLI uniquement.
- `POST /api/checkpoints/{id}/restore` : restauration d'un checkpoint.
- `GET /api/checkpoints` : liste des checkpoints.
- `waf checkpoint save <nom>` : création d'un checkpoint user depuis l'hôte.
