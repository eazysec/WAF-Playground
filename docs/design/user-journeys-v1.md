# Parcours utilisateur V1 — WAF Playground

Version : 1.0
Statut : référence de conception
Date : 2026-12-11

---

## Catalogue des états globaux

Ces états s'appliquent à toutes les pages et priment sur les états locaux de chaque zone.

| ID état | Nom | Composant affiché | Effet sur les actions |
|---|---|---|---|
| G-01 | Isolation non-PASS | `BlockingBanner` en bandeau plein-écran (haut de page) | Toutes les actions de lancement et de modification sont désactivées |
| G-02 | Chargement API | Skeleton visible dans chaque zone en attente | Navigation conservée ; aucune action destructive n'est proposée |
| G-03 | Erreur API | Message d'erreur contextuel + bouton "Réessayer" | Actions dépendantes de la ressource en erreur désactivées |
| G-04 | Valeur inconnue | `UnknownIndicator` affichant "Inconnu" ou "—" selon le contexte | Aucune déduction n'est faite ; l'état réel est affiché tel quel |

**Règle fondamentale.** Les valeurs inconnues ne sont jamais masquées ni déduites d'un autre signal. Un code HTTP 403 ne prouve pas un blocage WAF : l'UI affiche l'état réel, et indique "Inconnu" ou "Non confirmé" tant que le WAF n'a pas fourni de preuve explicite (log, règle déclenchée, signal de blocage).

---

## PU-01 — Investigation d'une campagne existante

**Objectif.** L'utilisateur examine en détail les requêtes d'une campagne déjà exécutée : il remonte le trajet de chaque requête, identifie les règles déclenchées et évalue la précision du WAF.

### Préconditions

- Au moins 1 campagne en état `COMPLETED` ou `FAILED` existe.
- L'état d'isolation est `PASS` (sinon G-01 s'applique, les actions sont désactivées).
- L'API Events et l'API Campaigns répondent (sinon G-02 ou G-03).

### Étapes

| # | Page / composant | Action utilisateur | Résultat attendu |
|---|---|---|---|
| 1 | Dashboard | Clique sur une campagne dans la liste "Dernières campagnes" | Navigation vers la page Investigation, campagne pré-sélectionnée |
| 2 | Investigation — RequestJourney | Consulte le graphe React Flow (3 nœuds : runner, WAF, cible) | Les arêtes sont animées selon l'état de la requête sélectionnée (autorisé / détecté / bloqué) |
| 3 | Investigation — sélecteur de requête | Choisit une requête dans la liste latérale | Le graphe et le panneau de détail se mettent à jour |
| 4 | Investigation — panneau de détail | Consulte les onglets HTTP (requête brute + réponse) et Règles | `HttpDetail` affiche les en-têtes et le corps ; `RuleDetail` liste les règles déclenchées avec score et preuve |
| 5 | Investigation — panneau de détail | Clique sur "Rejouer" | La requête est renvoyée au runner ; les résultats s'affichent en temps réel dans le graphe |
| 6 | Investigation — panneau de détail | Clique sur "Ajuster règle" | Formulaire d'ajustement de la règle déclenchée (seuil, exclusion, désactivation) ; confirmation requise avant application |
| 7 | Investigation | Consulte la légende des états | La légende est toujours visible ; elle inclut l'état "Inconnu" et sa signification |

### Postconditions

- L'état de la campagne n'a pas changé (consultation seule).
- Si "Rejouer" a été utilisé, un nouvel événement est créé et visible dans Events.
- Si "Ajuster règle" a été utilisé, la modification est tracée dans l'historique du profil WAF.

### États possibles par étape

| Étape | État nominal | État dégradé |
|---|---|---|
| 1 | Liste des campagnes chargée | G-02 (skeleton), G-03 (erreur + retry) |
| 2 | Graphe rendu avec arêtes animées | Arêtes grises si état non confirmé (G-04) |
| 3 | Panneau de détail mis à jour | G-02 pendant le chargement des données de la requête |
| 4 | Données HTTP et règles affichées | Champs manquants affichés "Inconnu" (G-04), jamais masqués |
| 5 | Résultat du rejeu affiché en temps réel | Timeout runner : message d'erreur + retry (G-03) |
| 6 | Formulaire d'ajustement affiché | Erreur d'application : message + aucun changement silencieux |
| 7 | Légende visible en permanence | — |

---

## PU-02 — Lancement d'une campagne de détection

**Objectif.** L'utilisateur configure et lance une nouvelle campagne : il choisit les scénarios d'attaque, le profil WAF et les options d'exécution, puis suit la progression en temps réel.

### Préconditions

- L'état d'isolation est `PASS`.
- Au moins 1 profil WAF est configuré.
- Au moins 1 scénario est disponible dans le catalogue.
- L'API Campaigns et l'API Runner répondent.

### Étapes

| # | Page / composant | Action utilisateur | Résultat attendu |
|---|---|---|---|
| 1 | Dashboard | Clique sur "Nouvelle campagne" | Navigation vers le formulaire de création |
| 2 | Création — sélection du profil | Choisit un profil WAF dans la liste déroulante | Le profil sélectionné affiche son nom, sa version et son mode (détection / prévention) |
| 3 | Création — sélection des scénarios | Sélectionne 1 ou plusieurs familles de scénarios (SQLi, XSS, path traversal, etc.) | Compteur de scénarios sélectionnés mis à jour ; estimation de durée affichée (non garantie) |
| 4 | Création — options | Configure le nombre de threads et le délai inter-requête | Valeurs validées en temps réel ; avertissement si valeurs hors plage recommandée |
| 5 | Création | Clique sur "Lancer" | Confirmation demandée (modale) : profil, nombre de scénarios, durée estimée |
| 6 | Modale de confirmation | Confirme | La campagne est créée (état `RUNNING`) ; navigation vers la page de suivi |
| 7 | Suivi — barre de progression | Observe la progression | Compteur de requêtes envoyées / total, barre de progression, événements en temps réel |
| 8 | Suivi | La campagne se termine | État passe à `COMPLETED` ou `FAILED` ; bouton "Voir les résultats" apparaît |
| 9 | Suivi | Clique sur "Voir les résultats" | Navigation vers Investigation (PU-01) ou Benchmark (PU-03) |

### Postconditions

- 1 campagne en état `COMPLETED` ou `FAILED` est créée.
- Les événements sont disponibles dans Events.
- Les métriques de la campagne sont calculées et disponibles pour comparaison.

### États possibles par étape

| Étape | État nominal | État dégradé |
|---|---|---|
| 1 | G-01 si isolation non-PASS : bouton "Nouvelle campagne" désactivé | — |
| 2 | Liste des profils chargée | G-02 (skeleton), G-03 (erreur) |
| 3 | Catalogue chargé | G-02 ; si catalogue vide, message explicite |
| 4 | Validation temps réel | Message d'erreur inline si valeur invalide |
| 5 | Modale de confirmation affichée | — |
| 6 | Campagne créée côté API | Erreur API : message + aucun état intermédiaire silencieux |
| 7 | Flux temps réel reçu | Perte de connexion : indicateur visible + tentative de reconnexion automatique |
| 8 | État `COMPLETED` ou `FAILED` affiché | `FAILED` : cause d'échec affichée (jamais masquée) |
| 9 | Navigation vers la page cible | — |

---

## PU-03 — Comparaison avant/après tuning

**Objectif.** L'utilisateur compare 2 campagnes (ou plus) pour mesurer l'impact d'un ajustement de règles : réduction des faux positifs, variation du taux de détection, évolution de la latence.

### Préconditions

- Au moins 2 campagnes en état `COMPLETED` existent.
- Les 2 campagnes ont été exécutées avec le même catalogue de scénarios (ou un sous-ensemble compatible).
- L'état d'isolation est `PASS`.

### Étapes

| # | Page / composant | Action utilisateur | Résultat attendu |
|---|---|---|---|
| 1 | Benchmark | Ouvre la page Benchmark | Sélecteurs de campagne vides ; message d'invitation à sélectionner |
| 2 | Benchmark — sélecteur campagne A | Choisit la campagne "avant tuning" | Métriques de la campagne A chargées |
| 3 | Benchmark — sélecteur campagne B | Choisit la campagne "après tuning" | Métriques de la campagne B chargées ; comparaison affichée côte à côte |
| 4 | Benchmark — matrices de confusion | Consulte les `ConfusionMatrix` des 2 campagnes | Vrais positifs, faux positifs, vrais négatifs, faux négatifs affichés avec dénominateur explicite |
| 5 | Benchmark — graphiques | Consulte les `MetricChart` (taux détection, faux positifs) et les percentiles de latence (P50, P95, P99) | Axes et unités affichés ; dénominateurs toujours visibles |
| 6 | Benchmark — familles de scénarios | Filtre par famille (SQLi, XSS, etc.) | Vue restreinte aux scénarios de la famille sélectionnée ; totaux recalculés |
| 7 | Benchmark — RadarChart (optionnel) | Consulte le RadarChart multi-axes | Chaque axe est nommé et son calcul est documenté au survol |
| 8 | Benchmark | Exporte le rapport | Fichier téléchargeable (PDF ou JSON) contenant les métriques et les conditions des 2 campagnes |

### Postconditions

- Aucune campagne n'est modifiée.
- Si un export a été déclenché, un fichier est disponible en téléchargement.

### États possibles par étape

| Étape | État nominal | État dégradé |
|---|---|---|
| 1 | Page vide avec invitation | G-03 si l'API liste ne répond pas |
| 2–3 | Métriques chargées | G-02 (skeleton par zone), G-04 si métriques manquantes |
| 4 | Matrices complètes | Cellules affichées "Inconnu" si données absentes (G-04) |
| 5 | Graphiques rendus | Axes affichés même si données partielles ; zones vides nommées |
| 6 | Filtrage côté client | — |
| 7 | RadarChart rendu | Absent si données insuffisantes (< 3 axes calculables) ; message explicite |
| 8 | Export déclenché | Erreur d'export : message + aucun fichier corrompu silencieux |

**Règle de comparaison.** L'interface ne produit pas de classement arbitraire ("meilleur WAF"). Elle affiche les métriques brutes avec leurs dénominateurs, les conditions d'exécution (profil, date, scénarios) et laisse l'utilisateur conclure.

---

## PU-04 — Challenge pédagogique

**Objectif.** L'utilisateur suit un challenge guidé : il reçoit un scénario d'attaque, configure le WAF pour le détecter sans générer de faux positifs, lance la campagne et obtient un score.

### Préconditions

- Au moins 1 challenge est disponible dans le catalogue pédagogique.
- L'état d'isolation est `PASS`.
- L'utilisateur n'a pas de campagne `RUNNING` en cours (1 seule campagne active à la fois).

### Étapes

| # | Page / composant | Action utilisateur | Résultat attendu |
|---|---|---|---|
| 1 | Catalogue des challenges | Consulte la liste des challenges disponibles | Chaque challenge affiche : titre, famille d'attaque, niveau de difficulté (1-5), statut (non commencé / en cours / terminé) |
| 2 | Catalogue | Clique sur un challenge | Page de détail : description du scénario, objectif chiffré (ex: "détecter ≥ 90 % des injections SQL sans déclencher de faux positif sur le trafic légitime"), règles autorisées à modifier |
| 3 | Challenge — configuration WAF | Modifie les règles autorisées | Prévisualisation des changements ; les règles hors périmètre du challenge sont verrouillées |
| 4 | Challenge | Clique sur "Lancer le challenge" | Confirmation : scénarios du challenge + règles modifiées affichés |
| 5 | Modale de confirmation | Confirme | Campagne de challenge créée (état `RUNNING`) ; suivi identique à PU-02 étapes 7–8 |
| 6 | Résultats du challenge | La campagne se termine | Score calculé selon la grille du challenge ; `ConfusionMatrix` et métriques affichés |
| 7 | Résultats | Consulte le détail des requêtes manquées | Navigation vers Investigation (PU-01) pré-filtrée sur les faux négatifs et faux positifs du challenge |
| 8 | Résultats | Clique sur "Réessayer" | Retour à l'étape 3 ; la configuration précédente est conservée comme point de départ |

### Postconditions

- Le challenge est marqué "terminé" avec le score obtenu.
- La campagne est disponible dans Events et dans Benchmark pour comparaison avec d'autres tentatives.
- Les règles WAF modifiées pendant le challenge peuvent être conservées ou annulées (choix explicite demandé).

### États possibles par étape

| Étape | État nominal | État dégradé |
|---|---|---|
| 1 | Liste des challenges chargée | G-02 (skeleton), G-03 (erreur) |
| 2 | Détail chargé | G-02 |
| 3 | Prévisualisation en temps réel | Règle invalide : message d'erreur inline |
| 4 | Modale de confirmation | — |
| 5 | Campagne créée | Erreur API : message explicite ; aucun état intermédiaire silencieux |
| 6 | Score affiché avec détail | Score "Inconnu" si calcul impossible (G-04) ; cause affichée |
| 7 | Navigation vers Investigation | — |
| 8 | Configuration précédente restaurée | — |
