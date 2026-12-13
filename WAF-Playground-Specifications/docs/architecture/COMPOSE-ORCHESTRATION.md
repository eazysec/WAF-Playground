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
