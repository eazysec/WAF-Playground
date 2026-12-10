# LOT-04 — Abstraction WAF et TLS

**Statut :** Non commencé. Orientations validées (D-14, D-15) — à confirmer lors de la validation humaine préalable au lot.
**Dépendances :** LOT-03 validé (ordre proposé, ajustable après accord).

---

## Orientations validées applicables

Ces orientations sont enregistrées dès à présent pour préparer le lot. Elles seront réexaminées et confirmées en détail lors de la validation humaine préalable au lot, conformément à DEV-002.

**D-14 — Second moteur WAF (Coraza) :**
- Adaptateur ModSecurity implémenté et validé en premier.
- Coraza intégré ensuite selon le même contrat d'interface (RPC versionné, voir WAF-ADAPTERS.md).
- Compatibilité OWASP CRS vérifiée pour les 2 moteurs.
- Différences de capacités et de comportement documentées.
- Reproductibilité des comparaisons garantie (versions exactes, configurations, conditions de mesure).
- Objectif : démontrer concrètement l'agnosticisme de l'architecture sans modifier Core/UI/scénarios.

**D-15 — TLS et CA locale :**
- CA locale auto-générée à l'installation, entièrement hors ligne, unique par installation.
- Option d'import de certificats personnalisés hors ligne (reproduction d'environnements entreprise).
- Clés privées protégées, jamais en git ni distribuées avec le projet.
- Gestion de la confiance (import de la CA dans le trust store de la VM), du renouvellement et de l'expiration.

---

## Objectif et périmètre

**Dans le périmètre :**
- SDK contrat d'adaptateur (D-06) : implémentation et validation
- Adaptateur no-WAF (baseline)
- Adaptateur Generic HTTP
- Adaptateur ModSecurity + OWASP CRS (référence)
- Adaptateur Coraza + OWASP CRS (second moteur V1)
- CA locale auto-générée, certificats par service, gestion trust/renouvellement/expiration
- Option import certificats personnalisés hors ligne
- Suite de conformité adaptateur
- Documentation des différences de capacités et de comportement entre les 2 moteurs

**Hors périmètre :**
- Fonctionnalités V2/V3
- Moteurs WAF autres que ModSecurity et Coraza
- SaaS ou WAF nécessitant une connectivité externe
- Publication ou diffusion externe

---

## Références

- Contrat d'adaptateur : [WAF-ADAPTERS.md](../../../architecture/WAF-ADAPTERS.md)
- Isolation réseau et TLS : [NETWORK-ISOLATION.md](../../../security/NETWORK-ISOLATION.md)
- Sécurité : [SECURITY.md](../../../security/SECURITY.md)
- Processus : [DEVELOPMENT.md](../../DEVELOPMENT.md)

---

## Risques identifiés (à préciser avant accord)

| Risque | Nature |
|---|---|
| Coraza et ModSecurity ont des différences de comportement sur certaines règles CRS | Différence de moteur, à documenter, pas à masquer |
| Scores propriétaires non équivalents entre moteurs | Ne pas supposer d'équivalence (voir WAF-ADAPTERS.md) |
| Gestion des certificats en environnement Minimal (faibles ressources) | À mesurer |
| Clés privées accidentellement incluses dans un commit | Risque git, à prévenir par `.gitignore` et hook pre-commit |

---

## Plan, critères et livrables

À détailler lors de la validation humaine préalable au lot, conformément à DEV-001 et DEV-002.

**Critère C-04 (esquisse) :** conformité du contrat d'adaptateur pour les 4 adaptateurs, démarrage sans OWASP CRS, validation des certificats avec vérification de chaîne, preuves datées, aucun flux réseau externe.

Sortie : tous critères vérifiés et accord humain explicite avant fusion et passage à LOT-05. Aucun test exécuté à ce stade.
