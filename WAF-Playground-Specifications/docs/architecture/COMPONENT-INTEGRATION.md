# Intégration des moteurs WAF et applications cibles

## INT-01 — Contrat commun
Chaque intégration possède un identifiant, une version, un registre de capacités, un contrat de configuration, des interfaces de cycle de vie, des erreurs documentées et des tests de conformité. Les capacités indisponibles sont explicitement signalées ; aucune télémétrie fictive ne doit être présentée comme observée.

## INT-02 — Moteurs WAF
Encapsuler configuration, règles, événements, normalisation et particularités de chaque moteur dans son adaptateur. Conserver les événements bruts disponibles et leur provenance. Le cœur ne doit pas dépendre de ModSecurity ou Coraza. L’ajout d’un moteur ne doit pas imposer de refonte du domaine ; toute extension de contrat est versionnée et approuvée.

## INT-03 — Applications cibles
Chaque cible dispose d’un packaging autonome : Dockerfile ou image amont, fragment Compose, configuration, réseau, volumes, healthcheck, fixtures, reset, instrumentation, documentation, tests et bundle offline. Une cible tierce peut ne pas supporter les quatre modes ou une instrumentation complète ; déclarer ces limites.

## INT-04 — Cible maison LOT-03
Conserver le service indépendant, les cinq modules initiaux et le registre extensible sous réserve du plan LOT-03 approuvé. Séparer trafic expérimental et administration. Étudier SQLite locale et ingestion interne versionnée avec idempotence, file persistante bornée, gestion des erreurs et signalement de perte de télémétrie. Ne pas partager le fichier SQLite principal. Le reset fonctionnel préserve les preuves et observations non synchronisées. Le mode Simulate est le défaut ; le mode Vulnerable reste soumis aux conditions de qualification et d’activation approuvées. Aucun effet simulé ne doit être présenté comme une compromission réelle.

## INT-05 — Corrélation et frontend
Distinguer correlationId partagé et observationId unique. Déclarer provenance, disponibilité, niveau de certitude et effets simulés. Une capture ASGI n’est pas une capture réseau exhaustive. Les contrats doivent permettre au Cyber Investigation Studio de représenter les flux et les limites de preuve sans dépendre d’un moteur particulier.

## INT-06 — Conformité
Fournir tests unitaires, tests de contrat, tests d’intégration isolés, fixtures reproductibles, tests de cycle de vie et documentation d’ajout d’une nouvelle intégration. Les tests de conformité doivent couvrir les capacités déclarées et les comportements indisponibles.
