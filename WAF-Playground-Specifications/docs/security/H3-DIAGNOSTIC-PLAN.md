# Plan de diagnostic H-3 — Lecture seule

**Statut :** ÉTUDE — diagnostic en lecture seule. Aucune modification autorisée sans accord explicite.
**Date :** 12/12/2026
**Référence :** H3-QUALIFICATION.md, SEC-006, infra/checks/check_isolation_host.sh (L110)
**Bloquant :** corrections non autorisées avant validation humaine séparée.

---

## Rappel de l'anomalie

`check_isolation_host.sh` contrôle H-3 tente de lire la table nftables chargée (`nft list ruleset`).
En cas d'échec de lecture (droits insuffisants, nft absent, TTY manquant), la branche de secours
vérifie uniquement la présence du fichier `/etc/nftables-waf-playground.conf`.
Si le fichier existe, le script retourne `PASS-PROXY` et code 0, sans avoir vérifié les règles effectives.

Conséquence : un consommateur (watchdog, script de campagne) peut interpréter ce résultat comme une
autorisation alors que le filtrage effectif est inconnu.

**Statut actuel :** INDÉTERMINÉ pour les règles effectives, FAIL pour le traitement du résultat H-3.

---

## Périmètre du diagnostic (lecture seule)

Ce plan décrit ce qu'il faut observer et mesurer, sans modifier aucun script, règle ou configuration.

---

## Étape D-H3-1 — Lire le code concerné

Fichier : `infra/checks/check_isolation_host.sh`, autour de la ligne 110.

Identifier :
- La commande de lecture nftables utilisée (ex. `nft list ruleset`, `nft list table inet ...`).
- La condition de bascule vers la branche de secours (code retour ≠ 0, variable vide, exception).
- Ce que la branche de secours vérifie exactement (nom du fichier, présence seule ou contenu).
- Ce que le script retourne dans chaque cas (code 0/1/2, message PASS-PROXY/PASS/FAIL/INDETERMINATE).
- Les consommateurs du résultat (variables, fonctions appelantes, scripts appelants).

Résultat attendu : cartographie des 3 cas (lecture réussie conforme, lecture réussie non conforme,
lecture indisponible) et de ce que le script produit dans chacun.

---

## Étape D-H3-2 — Reproduire la bascule en lecture seule

Sans modifier le script, identifier les conditions qui déclenchent la bascule vers la branche de secours :

1. **Droits manquants :** lancer `nft list ruleset` depuis un terminal non-root sans sudo configuré.
   Observer le code retour et le message d'erreur. Confirmer que c'est ce que le script voit.

2. **Fichier de configuration présent :** vérifier que `/etc/nftables-waf-playground.conf` existe
   sur le système courant (`ls -la /etc/nftables-waf-playground.conf`). Ne pas modifier.

3. **Table effective :** lancer `sudo nft list ruleset` (en root ou avec sudo). Comparer ce que
   les règles effectives contiennent avec ce que le fichier de configuration déclare.
   Toute différence est une divergence à noter.

Résultat attendu : confirmation que la bascule est déclenchable par un simple manque de droits,
et mesure de l'écart entre configuration sur disque et règles effectives.

---

## Étape D-H3-3 — Recenser les consommateurs du résultat H-3

Identifier tous les scripts ou services qui lisent le code retour ou la sortie de
`check_isolation_host.sh` ou de `check_watchdog.sh`.

Vérifier comment chacun traite :
- `PASS` (vrai positif, règles vérifiées).
- `PASS-PROXY` (règles non vérifiées, fichier seul).
- `FAIL` (anomalie détectée).
- Code 2 / INDÉTERMINÉ.

Résultat attendu : liste des consommateurs et de leur comportement face à `PASS-PROXY`.
Identifier ceux qui ne distinguent pas `PASS` de `PASS-PROXY`.

---

## Étape D-H3-4 — Vérifier IPv6

Même diagnostic que D-H3-2, mais pour la pile IPv6 :
- `nft list ruleset` ou `ip6tables -L FORWARD` selon ce que le script vérifie.
- Confirmer que le contrôle H-3 couvre IPv6 ou noter l'absence explicite.

Résultat attendu : confirmation de la couverture IPv6 ou identification d'un angle mort.

---

## Étape D-H3-5 — Documenter l'état observé

Produire une note synthétique (fichier de preuve daté) contenant :

| Observation | Valeur mesurée | Méthode |
|------------|----------------|---------|
| Commande nft utilisée en H-3 | (à remplir) | Lecture code |
| Condition de bascule | (à remplir) | Lecture code |
| Fichier `/etc/nftables-waf-playground.conf` présent | OUI / NON | ls |
| Règles effectives (sudo nft list ruleset) | (extrait) | nft |
| Divergence fichier / table effective | OUI / NON | Comparaison |
| Consommateurs identifiés | (liste) | grep |
| Couverture IPv6 | OUI / NON / PARTIEL | Lecture code |

---

## Ce que ce plan ne fait pas

- Ne modifie pas `check_isolation_host.sh` ni aucun autre script.
- Ne modifie pas les règles nftables ni iptables.
- Ne modifie pas la configuration réseau de la VM ou de l'hôte.
- Ne lance pas de campagne.
- Ne change pas le statut officiel de H-3 (INDÉTERMINÉ reste INDÉTERMINÉ jusqu'à correction validée).

---

## Prochaine étape (hors périmètre de ce plan)

La correction du script H-3 (étape D-H3-6 et suivantes) est un chantier séparé, autorisé
indépendamment. Référence : H3-QUALIFICATION.md, section « Correction proposée ».

**Ce document est un plan de lecture seule. Aucune action corrective sans accord explicite.**
