# Anomalie H-3 — contrôle effectif du filtrage hôte

**Statut au 13 décembre 2026** · **PASS** pour les protections effectives (kernel nftables). **PASS** pour le traitement du résultat H-3 (correction PASS-PROXY → INDÉTERMINÉ implémentée). Rattaché à l’exigence SEC-006.

## Constat

Dans `infra/checks/check_isolation_host.sh`, H-3 tente une lecture de la table nftables chargée. La branche de secours vérifie uniquement la présence du fichier de configuration. Elle s’applique après tout échec de lecture et laisse l’indicateur global d’échec inchangé. Le script peut donc afficher `PASS-PROXY` et renvoyer 0, même si les règles ne peuvent pas être vérifiées. La lecture de la table exigeait des droits supplémentaires lors de l’audit. [Code H-3](../../../infra/checks/check_isolation_host.sh#L110) · [Preuve de l’audit](../../../docs/preuves/audit-lot-01-d5-20261212/isolation-hote.txt)

Le résultat agrégé peut être consommé comme une autorisation par les scripts de supervision ou d’exploitation. La présence d’un fichier démontre l’existence d’une configuration sur disque. Le filtrage effectif et l’absence de relais restent indéterminés. L’utilisation du Studio avec les fixtures, sur le serveur local de développement, est indépendante de cette qualification.

## Correction proposée pour un chantier autorisé séparément

1. Distinguer une lecture effective conforme, une lecture effective non conforme et une lecture indisponible. Reporter les trois résultats au contrôle global et à tous ses consommateurs. Traiter FAIL et INDÉTERMINÉ comme bloquants pour toute campagne.
2. Identifier une exécution de lecture autorisée avec des privilèges minimaux. Vérifier les règles chargées, leurs chaînes, les interfaces attendues et les directions de filtrage. Garder la preuve du fichier comme information de diagnostic.
3. Qualifier avec fixtures en RED/GREEN puis en environnement contrôlé. Vérifier fichier seul, commande indisponible, accès refusé, table effective absente, règles incomplètes, règles conformes et état du consommateur fail-closed. Actualiser les preuves si le profil réseau ou les règles changent.
4. Rejouer les contrôles complémentaires applicables d’hyperviseur, Linux, Docker et application. Vérifier le refus de relais et les publications autorisées en IPv4/IPv6 sur des flux témoins contrôlés. Contrôler l’instance Docker interrogée, la cohérence des labels, la propagation des erreurs et le verrou qui empêche le lancement d’une campagne en cas d’état manquant. Consigner chaque résultat séparément.

La décision de corriger les mécanismes et d’effectuer les contrôles privilégiés reste à autoriser. Règles, scripts d’isolation, réseau de l’hôte et VM sont restés dans leur état initial pendant la reprise D5. La validation d’isolation et les exercices d’exploitation ont le statut **NON_EXÉCUTÉ** pour cette intervention.
