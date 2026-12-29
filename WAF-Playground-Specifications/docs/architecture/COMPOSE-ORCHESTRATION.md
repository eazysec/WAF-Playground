# Orchestration Docker Compose

## CMP-01 — Composition de référence
Maintenir une composition globale faisant autorité et des fragments réutilisables par composant fonctionnel. Étudier profiles, include ou fichiers complémentaires selon la version Compose réellement supportée. Éviter la duplication et les divergences de configuration. Vérifier la configuration résolue pour chaque combinaison supportée.

## CMP-02 — Organisation indicative
```text
deploy/
  compose.yaml
  compose.dev.yaml
  compose.test.yaml
  compose.offline.yaml
  components/
    frontend.yaml
    backend.yaml
    runner.yaml
    waf-modsecurity.yaml
    waf-coraza.yaml
    target-custom.yaml
    target-juice-shop.yaml
tests/qualification/
  lot-00/
  lot-02/
  lot-03/
```
Cette arborescence est illustrative, non une instruction de déplacement des fichiers. Les lots sont des unités temporaires de développement ; leurs compositions de qualification peuvent être dédiées, mais réutilisent les définitions fonctionnelles.

## CMP-03 — Profils
Prévoir un socle minimal, un profil par moteur WAF et par application cible lorsque pertinent, ainsi que des profils de développement et qualification. Définir les combinaisons supportées, dépendances, conflits de ports et prérequis. Les profils ne sont pas une frontière de sécurité. Le démarrage d’une cible ou d’un runner ne doit pas déclencher une campagne.

## CMP-04 — Réseaux et frontières de confiance
Séparer accès utilisateur, plan de contrôle, trafic expérimental et ingestion de télémétrie selon les besoins. Le runner communique avec le WAF ; la cible reçoit le trafic autorisé par la topologie. Les accès directs de qualification sont distincts et contrôlés. L’ingestion ne doit pas créer un relais vers l’extérieur ni exposer l’administration aux requêtes expérimentales. Les réseaux Docker internes ne remplacent pas l’isolation de la VM et les contrôles effectifs de l’hôte. Vérifier IPv4/IPv6, routage, ports publiés et communications interservices.

## CMP-05 — Exploitation
Définir healthchecks, disponibilité réelle, dépendances de démarrage, arrêt propre et persistance. Ne pas assimiler un conteneur démarré à un service prêt. Prévoir activation sélective et limites de ressources selon les profils VM. Les configurations de test ne doivent pas affaiblir les protections de production.

## CMP-06 — Qualification
Tester démarrage minimal, profils supportés, arrêt/redémarrage, indisponibilité d’un service, conservation des volumes, absence de téléchargement et de communications externes. Interdire toute campagne réelle tant que l’isolation applicable reste indéterminée.

## CMP-08 — Stratégie de composition par lots

La pile V1 est assemblée par `start-v1.sh` à partir de fichiers Docker Compose empilés dans l'ordre
des lots. Docker Compose fusionne les fichiers séquentiellement : chaque clé du dernier fichier
l'emporte sur les précédents.

### Fichiers de lot et leur rôle

| Fichier | Lot | Ce qu'il apporte |
|---------|-----|-----------------|
| `docker-compose.lot-04.yml` | LOT-04 | Socle : réseaux (`waf-lab-public`, `waf-lab-internal`, `waf-lab-management`), services `backend`, `target`, `target-baseline`, `frontend`. |
| `docker-compose.lot-04.modsecurity.yml` | LOT-04 | Service `waf` ModSecurity (image, réseaux, volumes). |
| `docker-compose.lot-05.yml` | LOT-05 | Service `runner` (exécution des scénarios). |
| `docker-compose.lot-06.yml` | LOT-06 | Ajustements runner (env, dépendances). |
| `docker-compose.lot-07.yml` | LOT-07 | Variables d'environnement backend (feature flags LOT-07). |
| `docker-compose.lot-08.yml` | LOT-08 | Image backend `lot-08`, bind mounts API routers. |
| `docker-compose.lot-09.yml` | LOT-09 | Image backend `lot-09` (télémétrie native). Image WAF `lot-09`. |
| `docker-compose.lot-09.coraza.yml` | LOT-09 | Override WAF : image Coraza (activé avec `--waf coraza`). |
| `docker-compose.lot-12.yml` | LOT-12 | Image backend `lot-12`, bind mounts `targets.yml` et `backend-experiments.py`. Override WAF (nginx-coraza.conf). |
| `docker-compose.lot-13.yml` | LOT-13 | Image backend `lot-13` (HTTPQL, annotations, M&R). |
| `docker-compose.lot-14.yml` | LOT-14 | Bind mount `waf_config.py` étendu. Image WAF `lot-14` (modsec-watcher.sh). |

### Pourquoi certains lots n'ont pas de fichier compose

Un fichier compose n'existe que si un lot modifie l'infrastructure Docker (nouveau service, nouvelle
image, volumes, réseaux, variables d'environnement). Les lots purement applicatifs n'en ont pas :

- **LOT-03** : remplacé par LOT-04. Lot-03 définit 2 réseaux et les services de base sans WAF.
  LOT-04 repart d'une architecture à 3 réseaux (ajout du WAF entre les 2 réseaux) avec des noms
  de réseaux différents. Lot-04 est un remplacement complet, pas une surcharge.
- **LOT-10** : HTTP Playground. Livraison purement frontend/backend (nouvelles routes, migrations
  Alembic, composants React). Aucun nouveau service ni image Docker.
- **LOT-11** : Fuzzer, Encoder/Decoder, Librairie payloads, Comparaison PL. Même situation :
  tout en frontend/API, aucun changement d'infrastructure.

### Règle de contribution

Avant tout nouveau lot, déterminer si la livraison nécessite :
1. Un nouveau service ou une nouvelle image : créer `docker-compose.lot-XX.yml` minimal.
2. Un override d'un service existant (image, bind mount, env) : idem.
3. Uniquement du code applicatif (routes, migrations, composants) : pas de fichier compose ;
   le code est embarqué dans l'image du lot précédent ou déployé via bind mount existant.

## CMP-07 — Fragment frontend

**Statut :** ÉTUDE — voir [FRONTEND-PACKAGING-STUDY.md](FRONTEND-PACKAGING-STUDY.md). Décision requise avant LOT-04.

Fragment `deploy/components/frontend.yaml` proposé (non créé) :
- Service `frontend` : image Nginx + build Vite, profil `frontend` ou `full`.
- Réseau : `waf-lab-management` (accès API backend interne uniquement).
- Port publié : `192.168.56.101:8080:80` en transitoire, `192.168.56.101:443:443` en LOT-04 (TLS).
- Backend non publié sur host-only en mode production (proxy interne uniquement).
- `depends_on: backend: condition: service_healthy`.

Fragment `deploy/components/frontend-demo.yaml` proposé (non créé) :
- Service `frontend-demo` : image Nginx + données simulées statiques, profil `demo`.
- Pas de backend nécessaire.
- Port publié : `192.168.56.101:8081:80`.

Profils Compose à prévoir : `minimal` (backend seul), `dev` (Vite séparé), `demo` (frontend sans backend), `lot-03`, `lot-04`, `full`.

Règle : un profil ne déclenche jamais de campagne réelle automatiquement.
La topologie réseau associée au frontend fait l’objet de ST-02 (NETWORK-TOPOLOGY-V1.md).
