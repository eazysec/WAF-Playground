---
id: W-01
version: "1.0"
status: READY
# lot_minimum: LOT-00 (remplacé par required_capabilities)
required_capabilities: []
requires_checkpoint: false
niveau: 1/5
duree: 30-45 min (estimé)
modalites: [guidée, semi-guidée, autonome]
---

# W-01 — Découverte du laboratoire et de son isolation

## Objectifs pédagogiques

À l'issue de cet atelier, l'apprenant est capable de :
- Décrire l'architecture générale du WAF Playground (VM, Docker, réseau host-only).
- Identifier les 4 niveaux d'isolation : hyperviseur, Linux, Docker, application.
- Vérifier l'isolation réseau via les scripts de contrôle fournis.
- Expliquer ce que signifie "fail-closed" dans ce contexte.
- Localiser les preuves de qualification dans le dépôt.

## Niveau et durée indicative

Niveau 1/5 (aucun prérequis technique avancé). Durée : 30 à 45 minutes (estimé, non mesuré en contexte pédagogique).

## Prérequis techniques

- VM WAF Playground démarrée et accessible depuis l'hôte.
- Connexion SSH à la VM (ou console VirtualBox).
- Dépôt cloné dans la VM.

## Prérequis pédagogiques

Aucun.

## Configuration initiale

Depuis l'hôte, vérifier que la VM est joignable :

```bash
ping -c 2 192.168.56.101   # adapter selon l'adresse host-only configurée
# Attendu : 2 paquets reçus, 0 % de perte
```

Depuis la VM (connexion SSH ou console) :

```bash
docker compose -f /chemin/vers/WAF-Playground/docker-compose.yml ps
# Attendu : backend en état "healthy" (ou aucun conteneur si profil minimal non démarré)
```

## Scénarios techniques réutilisés

Aucun. Cet atelier utilise les scripts d'isolation fournis dans `infra/checks/`.

## Déroulement pratique

### Étape 1 — Architecture du laboratoire (10 min)

Depuis la documentation du dépôt (`WAF-Playground-Specifications/docs/`), répondre aux 5 questions suivantes sans aide :

1. Sur quel système d'exploitation tourne la VM ?
2. Quel hyperviseur fait tourner la VM ?
3. Quel type de réseau relie l'hôte à la VM ?
4. Quels services tournent dans des conteneurs Docker ?
5. Quelle est l'adresse IP de la VM sur le réseau host-only ?

### Étape 2 — Contrôles d'isolation hôte (10 min)

Depuis la machine hôte (pas la VM) :

```bash
cd /chemin/vers/WAF-Playground

# Lancer les contrôles hôte
bash infra/checks/check_isolation_host.sh
```

Résultat attendu : tous les contrôles PASS.

Noter le nombre de contrôles exécutés et les frontières vérifiées.

### Étape 3 — Contrôles d'isolation VM (10 min)

Depuis la VM :

```bash
cd ~/WAF-Playground  # adapter selon l'emplacement du dépôt dans la VM

# Lancer les contrôles VM
bash infra/checks/check_isolation_vm.sh
```

Résultat attendu : 11/11 PASS. Ces résultats correspondent aux preuves de qualification du LOT-00 (`docs/preuves/T-00-*.txt`).

### Étape 4 — Test du fail-closed (10 min)

Depuis l'hôte, vérifier qu'une cible interne n'est pas accessible directement :

```bash
# Tentative d'accès à un port non exposé (doit échouer)
curl --connect-timeout 5 http://192.168.56.101:8080/health
# Attendu : connection refused, timeout ou "No route to host"

# Accès légitime au backend (doit réussir si backend démarré)
curl http://192.168.56.101:8000/health
# Attendu : 200 OK avec JSON {"status": "ok"} ou équivalent
```

Si le backend n'est pas démarré, démarrer le profil minimal depuis la VM :

```bash
docker compose up -d
curl http://192.168.56.101:8000/health
```

## Observations attendues

- Tous les contrôles d'isolation hôte : PASS.
- 11/11 contrôles VM : PASS.
- Port 8080 (non exposé) : refus de connexion depuis l'hôte.
- Port 8000 (backend) : réponse 200 OK depuis l'hôte.
- Depuis la VM : impossible de joindre internet (nftables + `internal: true`).

Ces observations sont cohérentes avec les preuves de qualification LOT-00. Elles ne constituent pas des résultats observés lors d'une session pédagogique.

## Questions de réflexion

1. Pourquoi la cible n'est-elle pas accessible directement depuis l'hôte ?
2. Que se passe-t-il si le Watchdog détecte une anomalie réseau ?
3. Quelle est la différence entre l'isolation Docker (`internal: true`) et les règles nftables de la VM ?
4. Pourquoi le profil "Minimal" peut-il ne pas inclure le WAF ?
5. Comment vérifier qu'un service ne publie pas sur `0.0.0.0` ?

## Indices progressifs

1. "L'adresse IP de la VM sur le réseau host-only est visible dans la configuration VirtualBox, ou via `ip addr` dans la VM."
2. "Le script `check_isolation_host.sh` vérifie 4 niveaux d'isolation. Lire son contenu pour comprendre ce que chaque contrôle vérifie."
3. "La commande `docker network inspect waf-lab-internal` indique si le réseau est `internal: true`. Un réseau `internal: true` n'a pas de route vers l'extérieur de la VM."
4. "`nft list ruleset` depuis la VM liste les règles nftables actives. Les règles DROP indiquent les flux bloqués."
5. "`ss -tlnp` liste les ports en écoute avec leur adresse d'écoute. `0.0.0.0` ou `::` signale un binding wildcard non autorisé."

## Erreurs fréquentes

- Essayer de joindre la cible depuis l'hôte et penser que c'est un bug : c'est le comportement attendu (cible non exposée sur host-only).
- Lancer les contrôles VM depuis l'hôte au lieu de la VM.
- Confondre le port 8000 (backend, exposé) avec les ports internes Docker (non exposés).

## Critères de réussite

- [ ] 5 questions de l'étape 1 répondues sans aide.
- [ ] Contrôles hôte exécutés, résultat noté.
- [ ] 11/11 contrôles VM PASS, résultat noté.
- [ ] Test fail-closed : port non exposé injoignable, backend joignable.
- [ ] Réponses aux 5 questions de réflexion.

## Correction pédagogique

**Réponses aux questions :**

1. La cible n'est pas exposée sur host-only : aucun port publié dans le Compose (décision D-17). Seul le backend est accessible sur 192.168.56.101:8000. La cible est uniquement accessible depuis les conteneurs sur le réseau Docker interne.
2. Si le Watchdog détecte une anomalie, il bascule en fail-closed : arrêt des services marqués `waf-vulnerable=true`. Aucune campagne ne peut démarrer tant que le Watchdog n'est pas HEALTHY.
3. `internal: true` empêche le réseau Docker d'accéder aux interfaces réseau de la VM (et donc à internet). Les règles nftables empêchent la VM elle-même d'accéder à internet, même en dehors de Docker. Les 2 mécanismes sont complémentaires et indépendants.
4. Le profil Minimal minimise les composants actifs simultanément pour tenir dans un profil 2 vCPU / 4 Go RAM. Le WAF consomme des ressources supplémentaires et n'est pas nécessaire pour les ateliers de découverte de l'infrastructure.
5. `ss -tlnp` ou `netstat -tlnp` liste les ports en écoute avec leur adresse. `0.0.0.0` indiquerait un binding wildcard non autorisé qui exposerait le service sur toutes les interfaces, y compris host-only.

## Références techniques

- Décisions D-12 (isolation), D-17 (flux host-only autorisés), D-19 (cycle de vie VM)
- `WAF-Playground-Specifications/docs/security/NETWORK-ISOLATION.md`
- `WAF-Playground-Specifications/docs/security/NETWORK-TOPOLOGY-V1.md`

## Conservation des preuves

Pour une évaluation formelle, conserver :
- Sortie complète de `check_isolation_host.sh` (texte horodaté).
- Sortie complète de `check_isolation_vm.sh` (texte horodaté).
- Résultats des 2 commandes curl de l'étape 4.
- Réponses aux 5 questions de réflexion.

## Retour à l'état initial

Cet atelier n'entraîne aucune modification de l'état du laboratoire. Aucune action de remise à zéro nécessaire.

## Critères et preuves de qualification de l'atelier

**Statut READY :** LOT-00 qualifié, preuves disponibles (`docs/preuves/T-00-*.txt`). Atelier complet. Qualification pédagogique non encore effectuée.

**Base technique disponible :** 11/11 contrôles d'isolation VM PASS (qualification LOT-00). Les observations attendues sont cohérentes avec ces résultats.

**Conditions de passage à QUALIFIED :**
- Atelier exécuté par au moins 1 apprenant sur le lab réel.
- Preuves datées disponibles pour toutes les étapes.
- Observations confirmées conformes aux attentes.

**Requalification nécessaire si :** évolution des règles nftables, changement de topologie réseau, modification du profil Compose minimal, changement d'adresse IP host-only.
