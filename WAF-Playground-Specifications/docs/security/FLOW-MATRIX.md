# Matrice de flux proposée (ports à valider)
| Source | Destination | Port/protocole proposé | Raison |
|---|---|---|---|
| Console VM | UI loopback | TCP 8443 HTTPS | Administration |
| UI | API | TCP 8000 HTTP interne | Pilotage |
| Core | Runner | TCP 8001 RPC interne | Jobs |
| Core | Adaptateur | TCP 8002 RPC interne | Contrôle |
| Runner | WAF ingress autorisé | TCP 443 HTTPS | Tests |
| WAF | Cible backend dédiée | TCP 8443 HTTPS | Rechiffrement |
| Runner | Baseline dédiée | TCP 443 HTTPS | Référence |
| Collecteur | Sources autorisées | TCP 8003 RPC interne ou volume RO | Preuves |
| Tout autre flux | Toute destination | Tous | Refus |
Réseaux management, execution, ingress, backend par instance, observation et baseline. Aucun routage transversal ; contrôler les conteneurs multiréseaux. DNS interne limité aux services autorisés ; validation des destinations résolues et redirections désactivées par défaut. Les ports ne sont pas des décisions validées. Vérifier aussi les réponses stateful et accès hôte.
