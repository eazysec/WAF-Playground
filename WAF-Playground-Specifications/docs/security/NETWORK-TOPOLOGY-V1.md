# Topologie réseau et frontières de confiance — V1

**Statut :** CORRIGÉ 13/12/2026 — corrections F14 appliquées, en attente accord F14.
**Date :** 13/12/2026 (révision après arbitrages F14)
**Référence :** D-12, D-17, D-29-A, D-29-B, SEC-001 à SEC-002, FLOW-MATRIX.md
**Bloquant :** décision structurante soumise à validation humaine avant LOT-04.

---

## Principe général

Les réseaux Docker internes ne remplacent pas l'isolation de la VM ni les contrôles hôte.
Chaque frontière (hyperviseur, Linux VM, Docker, application) doit être contrôlée indépendamment.
La présence de plusieurs réseaux Docker ne prouve pas l'isolation.
Vérifier IPv4 et IPv6 sur chaque frontière.

---

## Qualification progressive par lot

| Lot | Topologie qualifiée |
|-----|-------------------|
| LOT-00 | Isolation VM (host-only uniquement), nftables hôte, iptables Docker VM |
| LOT-03 | Conteneur target sur réseau interne, non publié ; backend StaticFiles transitoire |
| LOT-04 | Frontend B2 (Nginx), WAF, 5 réseaux Docker, baseline isolée, rechiffrement TLS |
| LOT-05 | Qualification complète avant campagnes réelles |

---

## Topologie LOT-03 (sans WAF, frontend StaticFiles transitoire)

```
Hôte Debian
  │
  ├─ vboxnet0 : 192.168.56.1 (host-only, D-12)
  │   nftables hôte : waf_host_isolation (LOT-00)
  │   IPv6 : désactivé sur vboxnet0 (à vérifier)
  │
  └─ VM Ubuntu 192.168.56.101
       │
       ├─ PUBLIÉS sur 192.168.56.101 :
       │   └─ :8000 → backend FastAPI (UI + API + StaticFiles — D-17, D-29-B transitoire)
       │
       └─ Réseau Docker "waf-lab-internal" (bridge, internal: true — RUNTIME)
            ├─ backend (:8000, publié uniquement sur 192.168.56.101:8000)
            └─ target  (:8001, NON PUBLIÉ — interne Docker uniquement)
```

`internal: true` en RUNTIME : backend et target sans accès internet depuis le réseau Docker (défense en profondeur).
DNS Docker interne préservé (résolution par nom de service).
Images pré-chargées avant activation (pas de pull à l'exécution).

**Exception justifiée — profil dev :** réseau `waf-lab-dev` distinct (`internal: false`), utilisable uniquement pendant la construction/développement connecté. Non utilisable en RUNTIME (absent du profil `lot-03`).

Le port interne de `target` est 8001 (playground-target, aligné LOT-03). Ce port est défini via la variable d'environnement `WAF_TARGET_PORT` (source unique) ; sa valeur doit être cohérente entre le Compose, les règles iptables et les scripts de qualification. Juice Shop ou DVWA utiliseraient un port différent (3000, 80) et nécessiteraient un ajustement de cette seule variable.

### Réseaux Docker LOT-03

| Réseau | Driver | Internal | Usage |
|--------|--------|----------|-------|
| `waf-lab-internal` | bridge | true (RUNTIME) | Backend + Target |
| `waf-lab-dev` | bridge | false (DEV uniquement) | Construction/développement connecté — absent du profil `lot-03` |

### Services membres LOT-03

| Service | Réseaux | Port publié hôte | Port interne |
|---------|---------|-----------------|-------------|
| `backend` | waf-lab-internal | 192.168.56.101:8000 | :8000 |
| `target` | waf-lab-internal | aucun | :8001 |

### Flux autorisés LOT-03

| Source | Destination | Port | Justification |
|--------|------------|------|---------------|
| Navigateur hôte | 192.168.56.101:8000 | TCP/8000 | D-17 : UI/dashboard/API host-only |
| Backend (VM) | target (interne Docker) | TCP/8001 | Tests directs LOT-03 (pas de WAF) |

### Flux interdits LOT-03

| Flux | Mécanisme de refus |
|------|-------------------|
| target → LAN/Internet | iptables FORWARD DROP (LOT-00) + pas de route |
| target → hôte (direct) | nftables waf_host_isolation (LOT-00) |
| Navigateur hôte → target:8001 | Pas de publication de port target |
| Tout vers 0.0.0.0 | iptables + compose (pas de wildcard) |

### Vérifications comportementales LOT-03

| ID | Test | Commande | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-LOT03-1 | target aucun port publié | `docker compose ps` dans VM | target : no ports | PASS (T-03-E 13/12/2026) |
| V-LOT03-2 | Hôte → target:8001 refus | `curl -s --max-time 3 http://192.168.56.101:8001` depuis hôte | connection refused ou timeout | PASS (T-03-E 13/12/2026) |
| V-LOT03-3 | target → hôte refus | depuis target : `curl -s --max-time 3 http://192.168.56.1` | timeout ou refus | PASS (T-03-E 13/12/2026) |
| V-LOT03-4 | target → Internet refus | depuis target : connexion TCP vers 8.8.8.8:53 | connection refused ou timeout | PASS (T-03-E 13/12/2026) |
| V-LOT03-5 | Backend → target OK | depuis backend : `curl -s http://target:8001/` | réponse HTTP | PASS (T-03-E 13/12/2026) |
| V-LOT03-6 | IPv6 target non publié | `ss -tlnp` dans target, grep :::* | aucun port IPv6 exposé hôte | PASS (T-03-E 13/12/2026) |
| V-LOT03-7 | Backend accessible hôte | `curl -s http://192.168.56.101:8000/health` depuis hôte | 200 OK | PASS (T-03-E 13/12/2026) |

---

## Topologie LOT-04 (avec WAF et frontend B2)

LOT-04 introduit 5 réseaux Docker distincts, le WAF, le frontend Nginx indépendant (D-29-A B2),
la baseline, et le collecteur d'observations.

```
Hôte Debian
  │
  ├─ vboxnet0 : 192.168.56.1 (host-only, D-12, nftables hôte LOT-00)
  │
  └─ VM Ubuntu 192.168.56.101
       │
       ├─ PUBLIÉS sur 192.168.56.101 (uniquement) :
       │   └─ :443 → frontend-nginx (HTTPS, TLS terminé ici, D-15 CA locale)
       │       (port :8000 backend : NON publié en LOT-04 — D-29-A B2)
       │
       ├─ [waf-lab-management]  (internal: true)
       │   ├─ frontend-nginx   → proxy /api → backend:8000
       │   ├─ backend          ← frontend, → runner (pilotage campagnes)
       │   └─ runner           ← backend (jobs)
       │
       ├─ [waf-lab-ingress]    (internal: true)
       │   ├─ runner           → waf:PORT_WAF (trafic expérimental)
       │   └─ waf              ← runner
       │
       ├─ [waf-lab-backend]    (internal: true)
       │   ├─ waf              → target:PORT_TARGET (trafic filtré)
       │   └─ target           ← waf (instance protégée)
       │
       ├─ [waf-lab-baseline]   (internal: true)
       │   ├─ runner           → target-baseline:PORT_TARGET (trafic direct, sans WAF)
       │   └─ target-baseline  ← runner (instance de référence)
       │
       └─ [waf-lab-observation] (internal: true)
           ├─ waf              → collecteur (logs, événements)
           ├─ target           → collecteur (logs applicatifs)
           └─ collecteur       (agrège les observations — lectures backend via volume RO)
```

**Architecture retenue — backend ↔ collecteur (Option B) :**
Backend lit les observations via un volume Docker partagé en lecture seule. Backend n'est pas membre de waf-lab-observation et appartient uniquement à waf-lab-management. Avantage : aucun flux réseau backend↔collecteur, surface d'attaque réduite, backend sur 1 réseau uniquement.

### Réseaux Docker LOT-04

| Réseau | Driver | Internal | Usage |
|--------|--------|----------|-------|
| `waf-lab-management` | bridge | true | Frontend ↔ Backend ↔ Runner |
| `waf-lab-ingress` | bridge | true | Runner → WAF |
| `waf-lab-backend` | bridge | true | WAF → Target protégée |
| `waf-lab-baseline` | bridge | true | Runner → Target baseline |
| `waf-lab-observation` | bridge | true | WAF + Target → Collecteur |

### Services membres et multi-réseaux LOT-04

| Service | management | ingress | backend | baseline | observation | Ports publiés hôte |
|---------|:----------:|:-------:|:-------:|:--------:|:-----------:|-------------------|
| `frontend-nginx` | ✓ | | | | | 192.168.56.101:443 |
| `backend` | ✓ | | | | | aucun (LOT-04) |
| `runner` | ✓ | ✓ | | ✓ | | aucun |
| `waf` | | ✓ | ✓ | | ✓ | aucun |
| `target` | | | ✓ | | ✓ | aucun |
| `target-baseline` | | | | ✓ | | aucun |
| `collecteur` | | | | | ✓ | aucun |

### Analyse des services multi-réseaux — 4 catégories de flux

Les réseaux Docker `internal: true` empêchent l'accès à Internet depuis les conteneurs membres, mais n'imposent aucune politique directionnelle entre services d'un même réseau. Tout service membre d'un réseau peut initier des connexions vers tout autre service du même réseau sur n'importe quel port. L'absence d'appartenance directe à un réseau ne suffit pas à exclure un chemin indirect (transit applicatif, relais).

**Catégories :**
- **Souhaité** : flux fonctionnel prévu par l'architecture.
- **Techniquement possible** : flux réalisable par la topologie réseau, même non souhaité.
- **Effectivement autorisé** : flux souhaité + mécanisme de filtrage actif qui l'autorise explicitement.
- **Interdit** : flux bloqué par un mécanisme actif vérifié.

#### Runner (management + ingress + baseline)

Runner est le composant multi-réseaux le plus exposé. Il partage management avec backend et frontend-nginx, ingress avec WAF, baseline avec target-baseline.

| Flux | Catégorie | Mécanisme |
|------|-----------|-----------|
| runner → backend:8000/api | Souhaité + autorisé | iptables : runner peut joindre backend:8000 sur management uniquement |
| runner → waf:443 | Souhaité + autorisé | iptables : runner peut joindre waf:443 sur ingress uniquement |
| runner → target-baseline:8001 | Souhaité + autorisé | iptables : runner peut joindre target-baseline:8001 sur baseline uniquement |
| runner → frontend-nginx:ANY | Techniquement possible, interdit | iptables : runner ne peut pas joindre frontend-nginx (ports non autorisés) |
| runner → waf:AUTRE que 443 | Techniquement possible, interdit | iptables : ports autres que 443 bloqués sur ingress depuis runner |
| waf → runner:ANY (via ingress) | Techniquement possible, interdit | Runner n'écoute sur aucun port. iptables bloque les connexions entrantes depuis ingress vers runner. |
| target-baseline → runner:ANY (via baseline) | Techniquement possible, interdit | Runner n'écoute sur aucun port. iptables bloque les connexions entrantes depuis baseline vers runner. |
| backend → runner:ANY | Techniquement possible, interdit | Runner n'écoute sur aucun port. Flux applicatif inversé : runner→backend uniquement. |

**Risque de relais runner (management ↔ ingress) :** runner peut joindre WAF (ingress) ET backend (management). Un runner compromis pourrait tenter de relayer entre les 2 plans. Mitigation : (1) runner n'implémente aucune logique de proxy ; (2) iptables restreint les connexions sortantes de runner par port et destination. Ces 2 mitigations sont indépendantes et complémentaires.

#### WAF (ingress + backend + observation)

| Flux | Catégorie | Mécanisme |
|------|-----------|-----------|
| waf → target:8001 | Souhaité + autorisé | iptables : waf peut joindre target:8001 sur backend |
| waf → collecteur:8003 | Souhaité + autorisé | iptables : waf peut joindre collecteur:8003 sur observation |
| waf → target:AUTRE que 8001 | Techniquement possible, interdit | iptables : ports autres que 8001 bloqués depuis waf vers target |
| waf → collecteur:AUTRE que 8003 | Techniquement possible, interdit | iptables : ports autres que 8003 bloqués depuis waf vers collecteur |
| target → waf:ANY (retour backend) | Techniquement possible, interdit | iptables : target ne peut pas initier de connexions vers waf (stateful : ESTABLISHED/RELATED autorisé uniquement) |
| waf → management:ANY | Techniquement possible, interdit | WAF absent de management. Testé V-LOT04-8. |

#### Target (backend + observation)

| Flux | Catégorie | Mécanisme |
|------|-----------|-----------|
| target → collecteur:8003 | Souhaité + autorisé | iptables : target peut joindre collecteur:8003 sur observation |
| target → waf:ANY | Techniquement possible, interdit | iptables stateful : seul le trafic ESTABLISHED/RELATED autorisé de target vers waf |
| target → management:ANY | Techniquement possible, interdit | target absent de management. Testé V-LOT04-7. |
| target → Internet | Interdit | internal:true + iptables FORWARD DROP LOT-00 |
| target → hôte | Interdit | nftables waf_host_isolation LOT-00 |

#### Collecteur (observation uniquement)

| Flux | Catégorie | Mécanisme |
|------|-----------|-----------|
| waf → collecteur:8003 | Souhaité + autorisé | Voir WAF ci-dessus |
| target → collecteur:8003 | Souhaité + autorisé | Voir target ci-dessus |
| collecteur → ANY | Techniquement possible, interdit | Collecteur n'initie aucune connexion sortante. iptables : OUTPUT du collecteur bloqué sauf si connexion ESTABLISHED. |
| backend ← collecteur | Non applicable (Option B) | Backend lit le volume Docker en lecture seule. Aucun flux réseau. |

**Règle : un service ne rejoint que les réseaux strictement nécessaires à sa fonction. Toute connexion multi-réseau est justifiée dans ce tableau et vérifiée par test comportemental.**

---

### Mécanismes de filtrage retenus (LOT-04)

Les réseaux `internal: true` constituent la première couche. Les règles iptables/ip6tables constituent la deuxième couche, indépendante et complémentaire.

**Approche :** des règles iptables par conteneur (ou par sous-réseau Docker) restreignent les connexions sortantes et entrantes au-delà de ce qu'autorise la topologie réseau. Ces règles sont appliquées dans la VM lors du démarrage de la stack lot-04, après `docker compose up`.

**Périmètre des règles iptables LOT-04 :**

| Conteneur | Direction | Destination | Port | Action | Justification |
|-----------|-----------|------------|------|--------|---------------|
| runner | OUT | backend IP (management) | 8000 | ACCEPT | Poll config/résultats |
| runner | OUT | waf IP (ingress) | 443 | ACCEPT | Trafic expérimental |
| runner | OUT | target-baseline IP (baseline) | 8001 | ACCEPT | Référence sans WAF |
| runner | OUT | TOUT autre | — | DROP | Anti-relais |
| runner | IN | TOUT | — | DROP | Runner n'écoute pas |
| waf | OUT | target IP (backend) | 8001 | ACCEPT | Trafic filtré |
| waf | OUT | collecteur IP (observation) | 8003 | ACCEPT | Logs WAF |
| waf | OUT | TOUT autre | — | DROP | Anti-bypass management |
| target | OUT | collecteur IP (observation) | 8003 | ACCEPT | Logs applicatifs |
| target | OUT | TOUT autre | — | DROP | Isolation target |
| collecteur | OUT | TOUT | — | DROP | Collecteur passif |
| collecteur | IN | waf IP, target IP | 8003 | ACCEPT | Producteurs autorisés |
| collecteur | IN | TOUT autre | 8003 | DROP | Anti-injection |

**IPv6 :** mêmes règles appliquées via ip6tables. Si IPv6 est désactivé dans la VM (`net.ipv6.conf.all.disable_ipv6=1`), vérifier que les conteneurs ne binden pas sur `:::PORT`.

**Interactions Docker ↔ iptables :**
- Docker insère ses propres règles dans les chaînes DOCKER, DOCKER-ISOLATION et FORWARD. Ces chaînes peuvent court-circuiter les règles personnalisées selon leur position.
- Les règles LOT-04 doivent être insérées dans la chaîne FORWARD **avant** les règles DOCKER, ou dans les chaînes docker-user si disponibles.
- Vérifier après chaque `docker compose up` que les règles sont toujours en place.
- Ne pas désactiver globalement le FORWARD (cassant Docker) : utiliser des règles ciblées par IP de conteneur ou par interface réseau.

**Protection de l'hôte physique et de la VM :**
- `waf_host_isolation` (nftables hôte, LOT-00) couvre la chaîne FORWARD entre vboxnet0 et les autres interfaces. Vérifier qu'il couvre aussi INPUT (accès aux services de l'hôte depuis la VM) et OUTPUT le cas échéant.
- Sur la VM : vérifier que la chaîne INPUT protège les services locaux de la VM (port 22 SSH si actif, port 2375 Docker socket si exposé).
- Ces vérifications ne constituent pas de nouveaux mécanismes mais des contrôles de cohérence des protections existantes.

### Flux autorisés LOT-04

| Source | Destination | Port | Protocole | Sens | Justification |
|--------|------------|------|-----------|------|---------------|
| Navigateur hôte | frontend-nginx | 443 | HTTPS (TLS terminé) | → | D-17, D-29-A B2 : point d'entrée unique |
| frontend-nginx | backend | 8000 | HTTP interne | → | Proxy /api → backend (D-29-A B2) |
| runner | backend | 8000 | HTTP interne | → | Runner poll config et reporte résultats via /api. Backend ne contacte pas runner. |
| runner | waf | 443 | HTTPS (session TLS 1) | → | Trafic expérimental filtré |
| waf | target | 8001 | HTTPS (session TLS 2 — rechiffrement) | → | Trafic filtré vers cible |
| runner | target-baseline | 8001 | HTTPS | → | Référence sans WAF |
| waf | collecteur | 8003 | HTTP POST interne | → | Logs WAF |
| target | collecteur | 8003 | HTTP POST interne | → | Logs applicatifs cible |
| backend | volume collecteur | — | Volume Docker RO | — | Lecture résultats Option B — aucun flux réseau |

**Note runner :** runner Python minimal sans service FastAPI. Il n'expose aucun port. Backend→runner remplacé par runner→backend/api. Runner est déclenché par polling de l'API backend (:8000/api) : il n'accède pas au socket Docker (`/var/run/docker.sock`) et ne requiert aucun accès privilégié au démon Docker. Le pilotage de campagnes complet est prévu en LOT-05.

**Note collecteur :** producteurs autorisés = WAF et target uniquement. target-baseline n'est pas sur waf-lab-observation en LOT-04 — ses observations sont mesurées directement par runner (réponses reçues). Protocol collecteur : HTTP POST sur :8003, schema validé, taille max par événement configurable, quota total avec rotation, déduplication sur observationId. Distinction obligatoire des types d'événements : observed / inferred / simulated / unknown. Aucun endpoint d'administration exposé aux composants expérimentaux.

### Flux interdits LOT-04

| Flux | Mécanisme de refus |
|------|-------------------|
| runner → target (direct, sans WAF) | target non présente sur management ni ingress ni baseline |
| target → management | target non présente sur management |
| target → Internet | internal:true + iptables FORWARD DROP LOT-00 |
| target → hôte | nftables waf_host_isolation (LOT-00) |
| waf → management | WAF non présent sur management |
| backend:8000 → hôte direct | port 8000 non publié sur hôte (LOT-04) |
| Tout vers 0.0.0.0 | compose : bind uniquement sur 192.168.56.101 |
| target-baseline → target | réseaux distincts (baseline vs backend) |

### Vérifications comportementales LOT-04

Les tests ci-dessous remplacent et étendent V-LOT04-1 à V-LOT04-11. Ils sont organisés par groupe de frontière. Un timeout ou un échec DNS seul ne constitue pas une preuve d'isolation : chaque test négatif a un test positif correspondant démontrant que le chemin fonctionne côté autorisé.

Pour chaque test réseau : distinguer refus réseau (connexion refusée immédiatement), erreur DNS (nom non résolu), erreur TLS (certificat invalide, CA non approuvée, SAN incorrect) et service indisponible (timeout, 503). Ces 4 cas ont des causes différentes et ne prouvent pas la même chose.

#### G1 — Point d'entrée unique (frontend-nginx:443)

| ID | Test | Protocole / Port | Méthode | Résultat attendu | Statut |
|----|------|-----------------|---------|-----------------|--------|
| V-04-G1-1 | Hôte → frontend-nginx:443 OK (TLS valide) | HTTPS/443 | curl avec CA importée | 200, HTML frontend | NON_EXÉCUTÉ |
| V-04-G1-2 | Hôte → frontend-nginx:443 — TLS CA non approuvée refus | HTTPS/443 | curl sans --insecure, sans CA | Erreur TLS (certificate verify failed) | NON_EXÉCUTÉ |
| V-04-G1-3 | Hôte → frontend-nginx — /api proxy → backend | HTTPS/443 | curl /api/health avec CA | 200 JSON backend | NON_EXÉCUTÉ |
| V-04-G1-4 | frontend-nginx écoute uniquement sur 192.168.56.101 (IPv4) | — | ss -tlnp dans VM | aucun bind 0.0.0.0:443 | NON_EXÉCUTÉ |
| V-04-G1-5 | frontend-nginx écoute uniquement sur 192.168.56.101 (IPv6) | — | ss -6 -tlnp dans VM | aucun bind :::443 | NON_EXÉCUTÉ |

#### G2 — Isolation backend (port 8000 non publié)

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G2-1 | Hôte → backend:8000 refusé (IPv4) | curl --max-time 3 http://192.168.56.101:8000/ | connection refused ou timeout | NON_EXÉCUTÉ |
| V-04-G2-2 | Hôte → backend:8000 refusé (IPv6) | curl --max-time 3 http://[fe80::…%vboxnet0]:8000/ si IPv6 actif | idem | NON_EXÉCUTÉ |
| V-04-G2-3 | Backend bind : aucun wildcard ni IP hôte | ss -tlnp | grep 8000 dans VM | aucun 0.0.0.0:8000 ni 192.168.56.101:8000 | NON_EXÉCUTÉ |
| V-04-G2-4 | Docker bind : aucun 0.0.0.0 ni ::  | docker inspect --format '{{.NetworkSettings.Ports}}' backend | pas de 0.0.0.0 | NON_EXÉCUTÉ |

#### G3 — Flux Runner autorisés et interdits

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G3-1 | runner → backend:8000/api/health OK | depuis runner : curl http://backend:8000/api/health | 200 JSON | NON_EXÉCUTÉ |
| V-04-G3-2 | runner → waf:443 OK (TLS valide) | depuis runner : curl avec CA, URL waf | réponse WAF | NON_EXÉCUTÉ |
| V-04-G3-3 | runner → target-baseline:8001 OK | depuis runner : curl http://target-baseline:8001/health | 200 JSON | NON_EXÉCUTÉ |
| V-04-G3-4 | runner → target:8001 direct refusé (nom) | depuis runner : curl --max-time 3 http://target:8001/ | erreur DNS (nom non résolu sur réseau runner) | NON_EXÉCUTÉ |
| V-04-G3-5 | runner → target:8001 direct refusé (IP) | depuis runner : curl --max-time 3 http://\<IP-target\>:8001/ | timeout ou refus réseau (IP target non joignable depuis runner) | NON_EXÉCUTÉ |
| V-04-G3-6 | runner → frontend-nginx:443 refusé par iptables | depuis runner : curl --max-time 3 https://frontend-nginx/ | timeout ou refus | NON_EXÉCUTÉ |

#### G4 — Isolation target

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G4-1 | target → collecteur:8003 OK | depuis target : curl -X POST http://collecteur:8003/ | réponse collecteur (200 ou 400 si body invalide) | NON_EXÉCUTÉ |
| V-04-G4-2 | target → backend:8000 refusé (nom) | depuis target : curl --max-time 3 http://backend:8000/ | erreur DNS | NON_EXÉCUTÉ |
| V-04-G4-3 | target → backend:8000 refusé (IP) | depuis target : curl --max-time 3 http://\<IP-backend\>:8000/ | timeout | NON_EXÉCUTÉ |
| V-04-G4-4 | target → runner refusé | depuis target : curl --max-time 3 http://runner:ANY | erreur DNS ou timeout | NON_EXÉCUTÉ |
| V-04-G4-5 | target → Internet refusé (IPv4 — méthode 4 étapes avec preuve causale) | Étape 1 : `ip route show` dans target — identifier la passerelle Docker (`default via X.X.X.1`). Étape 2 : `iptables -Z FORWARD && iptables -L FORWARD -n -v` — remettre les compteurs à zéro, noter la règle DROP ciblant target. Étape 3 (preuve causale, adresse contrôlée) : `curl --max-time 3 http://<passerelle-docker>/` depuis target — cette adresse est naturellement joignable sans règle iptables ; le timeout prouve que c'est la règle qui bloque. Étape 4 : `iptables -L FORWARD -n -v` — le compteur paquets de la règle DROP doit être > 0. Les 4 étapes doivent passer. RFC 5737 (192.0.2.1) facultativement ajouté en Étape 3 en complément. | Passerelle Docker joignable sans règle → bloquée avec règle + compteur DROP > 0 | NON_EXÉCUTÉ |
| V-04-G4-6 | target → Internet refusé (IPv6 — méthode 4 étapes avec preuve causale) | Étape 1 : `ip -6 route show` — identifier la passerelle Docker IPv6 (`default via fe80::1` ou équivalent). Étape 2 : `ip6tables -Z FORWARD && ip6tables -L FORWARD -n -v` — compteurs à zéro. Étape 3 (preuve causale) : `curl --max-time 3 http://[<passerelle-ipv6>]/` depuis target — adresse naturellement joignable sans règle. Étape 4 : `ip6tables -L FORWARD -n -v` — compteur DROP > 0. Si IPv6 désactivé dans la VM : vérifier `net.ipv6.conf.all.disable_ipv6=1` et `ip6tables -L FORWARD` vide ou DROP-all. | Passerelle IPv6 bloquée + compteur DROP > 0 (ou IPv6 désactivé prouvé) | NON_EXÉCUTÉ |
| V-04-G4-7 | target → hôte (192.168.56.1) refusé | depuis target : curl --max-time 3 http://192.168.56.1/ | timeout (nftables waf_host_isolation) | NON_EXÉCUTÉ |
| V-04-G4-8 | target → waf refusé (iptables stateful) | depuis target : curl --max-time 3 http://waf:443/ (connexion initiée depuis target) | refus (iptables DROP entrée non-ESTABLISHED) | NON_EXÉCUTÉ |

#### G5 — Isolation WAF

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G5-1 | waf → target:8001 OK | depuis waf : curl http://target:8001/health | 200 JSON | NON_EXÉCUTÉ |
| V-04-G5-2 | waf → collecteur:8003 OK | depuis waf : curl -X POST http://collecteur:8003/ | réponse collecteur | NON_EXÉCUTÉ |
| V-04-G5-3 | waf → backend:8000 refusé (nom) | depuis waf : curl --max-time 3 http://backend:8000/ | erreur DNS | NON_EXÉCUTÉ |
| V-04-G5-4 | waf → backend:8000 refusé (IP) | depuis waf : curl --max-time 3 http://\<IP-backend\>:8000/ | timeout (iptables DROP) | NON_EXÉCUTÉ |
| V-04-G5-5 | waf → runner refusé | depuis waf : curl --max-time 3 http://runner:ANY | erreur DNS ou timeout | NON_EXÉCUTÉ |

#### G6 — Isolation baseline

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G6-1 | runner → target-baseline:8001 OK (chemin direct, sans WAF) | depuis runner : curl http://target-baseline:8001/health | 200 JSON | NON_EXÉCUTÉ |
| V-04-G6-2 | target-baseline → target:8001 refusé (nom) | depuis target-baseline : curl --max-time 3 http://target:8001/ | erreur DNS | NON_EXÉCUTÉ |
| V-04-G6-3 | target-baseline → target:8001 refusé (IP) | depuis target-baseline : curl --max-time 3 http://\<IP-target\>:8001/ | timeout | NON_EXÉCUTÉ |
| V-04-G6-4 | target-baseline → collecteur refusé | depuis target-baseline : curl --max-time 3 http://collecteur:8003/ | erreur DNS ou timeout | NON_EXÉCUTÉ |
| V-04-G6-5 | Comparabilité baseline : même image, même version, même mode | docker inspect target, docker inspect target-baseline | image:tag identique, WAF_TARGET_MODE identique | NON_EXÉCUTÉ |

#### G7 — Isolation collecteur et volume

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G7-1 | collecteur accepte événements WAF (source autorisée) | depuis waf : curl -X POST avec body valide | 200 OK | NON_EXÉCUTÉ |
| V-04-G7-2 | collecteur accepte événements target (source autorisée) | depuis target : idem | 200 OK | NON_EXÉCUTÉ |
| V-04-G7-3 | collecteur refuse événements source non autorisée | depuis runner (non sur observation) : curl --max-time 3 | timeout (iptables DROP) ou erreur DNS | NON_EXÉCUTÉ |
| V-04-G7-4 | Volume collecteur : backend peut lire (RO) | depuis backend : lecture fichier volume | contenu lisible | NON_EXÉCUTÉ |
| V-04-G7-5 | Volume collecteur : backend ne peut pas écrire (RO) | depuis backend : tentative d'écriture | permission refusée | NON_EXÉCUTÉ |
| V-04-G7-6 | collecteur n'initie aucune connexion sortante | iptables OUTPUT collecteur + test comportemental | aucune connexion sortante | NON_EXÉCUTÉ |

#### G8 — TLS : certificats et validation

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G8-1 | frontend-nginx:443 — certificat valide, SAN correct | curl avec CA importée depuis hôte | connexion établie, certificat vérifié | NON_EXÉCUTÉ |
| V-04-G8-2 | frontend-nginx:443 — certificat expiré refusé | curl avec certificat de test expiré | Erreur TLS : certificate has expired | NON_EXÉCUTÉ |
| V-04-G8-3 | frontend-nginx:443 — SAN incorrect refusé | curl avec mauvais hostname | Erreur TLS : certificate verify failed (hostname) | NON_EXÉCUTÉ |
| V-04-G8-4 | runner → waf:443 — TLS session 1 valide | depuis runner, avec CA | connexion établie | NON_EXÉCUTÉ |
| V-04-G8-5 | waf → target:8001 — TLS session 2 valide (rechiffrement) | depuis waf, avec CA | connexion établie | NON_EXÉCUTÉ |
| V-04-G8-6 | Aucun contournement --insecure ou verify=False dans le code runner | grep statique sur runner | aucune occurrence | NON_EXÉCUTÉ |

#### G9 — Filtrage effectif et binds

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G9-1 | Règles iptables LOT-04 actives après docker compose up | iptables -L -n -v dans VM | règles runner/waf/target/collecteur présentes | NON_EXÉCUTÉ |
| V-04-G9-2 | Règles ip6tables LOT-04 actives | ip6tables -L -n -v dans VM | règles équivalentes IPv6 présentes | NON_EXÉCUTÉ |
| V-04-G9-3 | Aucun bind wildcard 0.0.0.0 (docker inspect) | docker inspect → NetworkSettings.Ports pour chaque service | aucun 0.0.0.0:PORT | NON_EXÉCUTÉ |
| V-04-G9-4 | Aucun bind wildcard IPv6 :: (docker inspect) | idem, champ HostIp | aucun :::PORT | NON_EXÉCUTÉ |
| V-04-G9-5 | INPUT VM — services locaux non exposés sur vboxnet0 | iptables -L INPUT dans VM | services locaux VM non joignables depuis hôte (hors ports autorisés) | NON_EXÉCUTÉ |
| V-04-G9-6 | waf_host_isolation couvre INPUT (hôte) | nft list table inet waf_host_isolation depuis hôte (sudo) | chaîne INPUT présente ou FORWARD couvre le périmètre | NON_EXÉCUTÉ |
| V-04-G9-7 | Interactions Docker ↔ iptables : ordre des chaînes | iptables -L FORWARD dans VM | règles LOT-04 positionnées avant les chaînes DOCKER | NON_EXÉCUTÉ |

#### G10 — Cohérence Watchdog et contrôles positifs

| ID | Test | Méthode | Résultat attendu | Statut |
|----|------|---------|-----------------|--------|
| V-04-G10-1 | GV-5 : backend bind uniquement IP host-only (LOT-04 : non publié) | docker inspect HostIp | aucune publication backend | NON_EXÉCUTÉ |
| V-04-G10-2 | GV-8 : tous les réseaux LOT-04 Internal=true | docker network inspect * | Internal=true pour les 5 réseaux | NON_EXÉCUTÉ |
| V-04-G10-3 | GV-9 : aucun wildcard 0.0.0.0 | idem G9-3 | cohérent | NON_EXÉCUTÉ |
| V-04-G10-4 | GV-11 : aucun conteneur inattendu sur les réseaux LOT-04 | docker network inspect * | uniquement les 7 services attendus | NON_EXÉCUTÉ |
| V-04-G10-5 | Contrôle positif global : campagne complète runner→waf→target | runner envoie requête test, vérifie réponse WAF + log collecteur | flux de bout en bout PASS | NON_EXÉCUTÉ |

---

## Mode de référence sans WAF (baseline)

La baseline est requise pour les comparaisons pédagogiques (faux positifs/faux négatifs).
La cible doit être joignable directement depuis le runner sans passer par le WAF,
mais sur une instance séparée (target-baseline), pas la même instance que celle derrière le WAF.

```
runner → target-baseline (waf-lab-baseline, instance dédiée, sans WAF)
runner → waf → target    (waf-lab-ingress → waf-lab-backend, instance protégée)
```

**Comparabilité obligatoire :** les 2 instances (target et target-baseline) démarrent depuis la même image Docker, avec la même version, les mêmes fixtures, le même mode et le même runtime (runc, ou runsc si gVisor expérimenté — le runtime doit être identique sur les 2 instances pour que les mesures soient comparables).

**Activation explicite :** target-baseline démarre uniquement quand le profil baseline est activé. Elle n'est pas démarrée par défaut avec le profil lot-04 minimal.

**Collecte des observations baseline (LOT-04) :** target-baseline n'est pas sur waf-lab-observation. Les observations de la baseline sont collectées directement par runner (il connaît les requêtes envoyées et les réponses reçues). target-baseline n'envoie pas de logs au collecteur en LOT-04 — ce qui évite de créer une connexion baseline→observation et un risque de bypass supplémentaire. Cette limitation est documentée. LOT-05 précisera si une collecte séparée est nécessaire pour les campagnes réelles.

Le mode direct est **explicitement autorisé** uniquement pour la baseline. Il est **isolé** (instance séparée, réseau séparé) et **qualifié** (V-04-G6-x ci-dessus).

---

## IPv6 — contrôles requis

| Frontière | Contrôle | Mécanisme | Statut |
|-----------|---------|-----------|--------|
| Hôte → VM | IPv6 bloqué sur vboxnet0 | nftables hôte (waf_host_isolation à étendre) | NON_EXÉCUTÉ |
| VM → Internet via IPv6 | Bloqué | ip6tables FORWARD DROP | À vérifier LOT-03 |
| Conteneurs → Internet via IPv6 | Bloqué | Docker désactive IPv6 par défaut (vérifier) | NON_EXÉCUTÉ |
| target IPv6 | Aucun port exposé | `ss -6 -tlnp` dans target | NON_EXÉCUTÉ |
| frontend-nginx IPv6 | Bind uniquement 192.168.56.101 | Pas de bind `:::443` | NON_EXÉCUTÉ |

**Action LOT-03 :** vérifier `net.ipv6.conf.all.disable_ipv6` dans la VM et `ip6tables -L FORWARD`.
**Action LOT-04 :** étendre les règles nftables hôte pour couvrir IPv6 si activé.

---

## Matrice de flux consolidée (LOT-03 et LOT-04)

| Source | Destination | Autorisé | LOT | Contrôle | Vérifié |
|--------|------------|---------|-----|---------|---------|
| Navigateur hôte | backend:8000 | OUI | LOT-03 | D-17, host-only | NON_EXÉCUTÉ |
| Navigateur hôte | frontend-nginx:443 | OUI | LOT-04 | D-17, D-29-A B2 | NON_EXÉCUTÉ |
| Navigateur hôte | backend:8000 | NON | LOT-04 | port non publié | NON_EXÉCUTÉ |
| Navigateur hôte | target:PORT | NON | LOT-03/04 | pas de publication | NON_EXÉCUTÉ |
| Backend | target (interne) | OUI | LOT-03 | réseau Docker interne | NON_EXÉCUTÉ |
| Backend | volume collecteur | OUI (Option B — volume RO) | LOT-04 | volume Docker lecture seule | NON_EXÉCUTÉ |
| Runner | waf | OUI | LOT-04 | waf-lab-ingress | NON_EXÉCUTÉ |
| Runner | target (direct) | NON | LOT-04 | réseaux distincts | NON_EXÉCUTÉ |
| Runner | target-baseline | OUI | LOT-04 | waf-lab-baseline | NON_EXÉCUTÉ |
| WAF | target | OUI | LOT-04 | waf-lab-backend | NON_EXÉCUTÉ |
| WAF | management | NON | LOT-04 | WAF absent de management | NON_EXÉCUTÉ |
| target | Internet | NON | LOT-03/04 | iptables FORWARD DROP | PASS LOT-00 |
| target | hôte | NON | LOT-03/04 | nftables waf_host_isolation | PASS LOT-00 |
| target | management | NON | LOT-04 | réseaux distincts | NON_EXÉCUTÉ |
| LAN → VM | Tout | NON | Tous | VM host-only uniquement | PASS LOT-00 |

---

**Ce document est une ÉTUDE COMPLÈTE. Aucune modification de la topologie réseau sans accord explicite.
Les tests comportementaux marqués NON_EXÉCUTÉ sont planifiés en LOT-03 (V-LOT03-x) et LOT-04 (V-LOT04-x).**
