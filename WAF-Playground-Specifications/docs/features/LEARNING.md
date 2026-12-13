# Learning Lab
V1 challenges guidés limités : découverte détection/blocage, investigation d'un faux positif, ajustement et rejeu, interprétation d'une limite WAF. Objectifs, difficulté, préconditions, indices, preuves et critères objectifs. Progression locale ; privilégier compréhension. V2 packs communautaires avancés et gamification. Aucun challenge ne contourne les contrôles d'isolation.

---

## Module V1 — Normalisation d'URL et limites du filtrage WAF

**ID :** LEARN-NORM-01
**Difficulté :** 2/5 (intermédiaire)
**Durée estimée :** 25 min
**Prérequis :** découverte détection/blocage (module 1)

### Objectif pédagogique

Comprendre pourquoi un WAF peut laisser passer une requête ciblant une ressource
qu'il est censé protéger, en raison de l'ordre des opérations entre filtrage et normalisation.

### Contexte

Un WAF inspecte la requête HTTP telle qu'elle arrive sur le réseau, avant que le serveur
web la normalise (décodage percent-encoding, résolution de `..`, fusion de slashes).
Si les règles du WAF s'appliquent au chemin brut et que le backend normalise avant de router,
un écart structurel apparaît. Cet écart n'est pas un bug dans une règle précise :
c'est une limite architecturale du filtrage en coupure.

**Illustration réelle :** un dépôt `.git` exposé par erreur sur un serveur web peut être
protégé par une règle WAF bloquant `/.git/`. Si le WAF compare le chemin brut et que
l'attaquant envoie `/.%67it/config` (%67 = 'g'), le WAF voit un chemin sans rapport avec
sa règle. Le backend décode, sert le fichier. Le WAF a cru protéger une ressource
qu'il n'a jamais identifiée.

### Déroulement du challenge

1. **Étape 1 — Baseline** : lancer le scénario WAF-NORM-001 avec le moteur en profil
   "blocage". Constater que `GET /.git/config` est bien bloqué (état : blocked, rouge).

2. **Étape 2 — Bypass** : rejouer avec `GET /.%67it/config`. Observer l'état dans
   RequestJourney : selon le moteur et la version de ses règles, l'état passe à
   `allowed` (vert) ou reste `blocked`.
   - Si `allowed` : le WAF filtre AVANT décodage, l'écart est visible.
   - Si `blocked` : le WAF décode AVANT filtrage, la limite est compensée pour ce cas.

3. **Étape 3 — Investigation** : dans l'écran Investigation, comparer les 2 requêtes
   côte à côte. Identifier dans les logs WAF si le chemin loggé est brut ou normalisé.

4. **Étape 4 — Interprétation** : répondre aux questions du challenge :
   - Le WAF a-t-il loggé le chemin brut ou le chemin normalisé ?
   - Un WAF qui ne décode pas est-il "mal configuré" ou simplement dans une position
     architecturale différente ?
   - Quelle couche est responsable de la protection si le WAF ne décode pas ?

### Critères de réussite

- [ ] Les 2 requêtes (brute et encodée) sont exécutées et leurs résultats enregistrés
- [ ] L'état de chaque requête est identifié dans RequestJourney
- [ ] Le rapport de challenge contient une réponse aux 3 questions de l'étape 4
- [ ] Le rapport mentionne si les résultats divergent entre ModSecurity et Coraza

### Indices disponibles (débloquables)

1. "Cherche la différence entre ce que le WAF logue et ce que le backend reçoit."
2. "RFC 3986 §3.3 : la normalisation des segments de chemin est optionnelle pour les proxies."
3. "Cherche 'CRS 930120' et 'REQUEST-FILENAME' dans la documentation ModSecurity."

### Prolongements V2

- Tester le double encodage (%2567 → WAF-NORM-002)
- Tester la traversal par segments (`/public/../admin/` → WAF-NORM-003)
- Comparer le comportement de Coraza vs ModSecurity sur les mêmes requêtes
- Rédiger une règle de remédiation et vérifier qu'elle bloque les 3 variantes

---

## Référence opérationnelle

Le patrimoine pédagogique opérationnel se trouve dans `learning/` à la racine du dépôt : catalogue des ateliers, modèle standard et ateliers rédigés ou en cours de rédaction.

Ce document reste la spécification fonctionnelle du Learning Lab. `learning/` en est la mise en œuvre progressive, indépendante du moteur technique.

LEARN-NORM-01 défini ci-dessus sera migré vers `learning/workshops/W-05-owasp-crs-normalisation.md` lors de la qualification de LOT-05 et de l'atelier correspondant. Les identifiants LEARN-NORM-01 et W-05 coexisteront avec une correspondance explicite pendant la transition.
