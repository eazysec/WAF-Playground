# Vérification T-01-G — Prototype RequestJourney historique

12 décembre 2026 · LOT-01 · Chromium (google-chrome) headless · http://127.0.0.1:41739/investigation

**Périmètre :** vérification des 4 états du prototype historique à `/investigation`. Cette vérification ne vaut pas accord de bascule.

---

## Résultat

**13/13 PASS · 0 échec**

| Vérification | Résultat |
|---|---|
| Bouton état "blocked" présent | PASS |
| Bouton état "detected" présent | PASS |
| Bouton état "allowed" présent | PASS |
| Bouton état "unknown" présent | PASS |
| blocked : React Flow ≥ 3 nœuds | PASS (3 nœuds) |
| blocked : label décision visible | PASS |
| detected : React Flow ≥ 3 nœuds | PASS (3 nœuds) |
| detected : label décision visible | PASS |
| allowed : React Flow ≥ 3 nœuds | PASS (3 nœuds) |
| allowed : label décision visible | PASS |
| unknown : React Flow ≥ 3 nœuds | PASS (3 nœuds) |
| unknown : label décision visible | PASS |
| 0 erreur JS/console | PASS |

---

## Captures

| État | Capture |
|---|---|
| Bloqué | [t01g-blocked.jpg](t01g-blocked.jpg) |
| Détecté | [t01g-detected.jpg](t01g-detected.jpg) |
| Autorisé | [t01g-allowed.jpg](t01g-allowed.jpg) |
| Inconnu | [t01g-unknown.jpg](t01g-unknown.jpg) |

---

## Note

Le composant affiche 3 nœuds React Flow (Runner, WAF, Cible), 2 arêtes animées selon l'état, et 2 panneaux d'inspection (HTTP + WAF). La décision est correctement reflétée dans le panneau WAF pour chacun des 4 états. Le lien « Prévisualiser le Studio D5 » vers `/investigation/studio` est présent.

Accord de bascule RequestJourney → Studio D5 : **séparé, non inclus dans cette vérification**.
