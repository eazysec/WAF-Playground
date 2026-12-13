# Modèle standard d'atelier — WAF Playground

Référence normative pour la rédaction des ateliers pédagogiques. Copier ce fichier, remplacer les valeurs entre `<…>` et supprimer les sections sans pertinence pour l'atelier concerné.

---

## Frontmatter obligatoire

```yaml
---
id: W-XX                          # identifiant stable, jamais réutilisé
version: "1.0"                    # sémantique : majeure.mineure
status: PLANNED|DRAFT|READY|QUALIFIED|TO_REVALIDATE
lot_minimum: LOT-XX               # lot technique requis pour réaliser l'atelier
niveau: X/5                       # 1=débutant, 5=expert
duree: X min (estimé|mesuré)      # "estimé" jusqu'à la qualification
modalites: [guidée, semi-guidée, autonome, évaluation]
---
```

---

## Corps de l'atelier

### Objectifs pédagogiques

Ce que l'apprenant sera capable de faire à l'issue de l'atelier. Verbes d'action : identifier, expliquer, configurer, comparer, diagnostiquer. 3 à 6 items.

### Compétences visées

Compétences techniques et analytiques développées. Optionnel si couvert par les objectifs.

### Niveau et durée indicative

Niveau X/5. Durée : X minutes (estimé/mesuré).

### Prérequis techniques

Composants du lab nécessaires : profil Compose, services démarrés, outils disponibles offline.

### Prérequis pédagogiques

Ateliers précédents ou connaissances supposées. "Aucun" si W-01.

### Capacités techniques requises

Capacités SDK WAF, modules cible ou features backend nécessaires (ex. `waf_capability: "crs_blocking"`).

### Versions et configurations de référence

Versions des composants, variables d'environnement, profils Compose utilisés.

### Interfaces utilisables

CLI, API REST, dashboard — préciser ce qui est disponible et ce qui est planifié (non encore qualifiable).

### Configuration initiale

Commandes à exécuter avant de commencer. Vérification de l'état attendu (sortie attendue indiquée).

### Scénarios techniques réutilisés

Liste des identifiants YAML : `WAF-NORM-001`, `WAF-SQLI-001`, etc. "Aucun" si interaction manuelle directe.

### Déroulement pratique

Étapes numérotées. Chaque étape : objectif, commandes, ce qu'on observe. Marquer clairement les étapes planifiées non encore qualifiables avec `> *Planifié — LOT-XX requis.*`

### Observations attendues

Ce qu'on s'attend à voir. Libellé sous forme "attendu" jusqu'à la qualification. Ne jamais présenter comme des résultats observés ce qui ne l'a pas été sur le lab réel.

### Questions de réflexion

Questions ouvertes incitant à l'analyse, pas à la mémorisation. 3 à 6 questions.

### Indices progressifs

Indices débloquables par ordre de besoin. Formulés comme des pistes, pas des réponses directes.

### Erreurs fréquentes

Pièges courants et comment les éviter. Optionnel pour niveau 1.

### Pistes de diagnostic

Si l'atelier peut échouer pour des raisons techniques : comment investiguer. Optionnel.

### Critères de réussite

Liste de cases à cocher, vérifiables objectivement par l'apprenant ou le formateur.

### Correction pédagogique

Réponses aux questions de réflexion. Éléments d'évaluation pour le formateur.

### Références techniques

OWASP, CWE, CRS, décisions Dx, documents specs. Optionnel mais recommandé niveaux 2+.

### Conservation des preuves

Ce qu'il faut capturer, où le stocker, format attendu.

### Retour à l'état initial

Commandes pour remettre le lab dans son état de référence après l'atelier. Vérification de l'état final.

### Critères et preuves de qualification de l'atelier

Statut courant et ce qui a été vérifié. Conditions de passage au statut suivant. Requalification nécessaire si…

---

## Statuts

| Statut | Signification |
|--------|--------------|
| `PLANNED` | Identifié dans le catalogue, non rédigé |
| `DRAFT` | Rédaction en cours, prérequis partiellement disponibles |
| `READY` | Complet, prérequis disponibles, qualification pédagogique non effectuée |
| `QUALIFIED` | Exécuté et vérifié sur le lab réel, preuves datées disponibles |
| `TO_REVALIDATE` | Impacté par une évolution significative |

La qualification d'un lot technique ne constitue pas automatiquement la qualification d'un atelier.

## Sections obligatoires vs optionnelles

**Obligatoires :** id, version, status, lot_minimum, niveau, duree, objectifs pédagogiques, déroulement, observations attendues, critères de réussite, retour à l'état initial, critères de qualification.

**Optionnelles (selon pertinence) :** compétences visées, capacités techniques, références techniques, erreurs fréquentes, pistes de diagnostic, indices progressifs.

Supprimer une section sans pertinence plutôt que la laisser vide ou la remplir artificiellement.

## Niveaux de difficulté

| Niveau | Public cible |
|--------|-------------|
| 1/5 | Débutant — aucune connaissance WAF requise |
| 2/5 | Initié — notions HTTP et réseau |
| 3/5 | Intermédiaire — pratique des outils, lecture de logs |
| 4/5 | Avancé — configuration WAF, analyse comparative |
| 5/5 | Expert — rédaction de règles, audit, challenges CTF |
