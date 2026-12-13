# Mesures locales et ressources

## Hôte, matrice comparative

| Indicateur | React historique | React D5 | Rejeu D5 ×4 |
|---|---:|---:|---:|
| Première disponibilité, une mesure (ms) | 238,45 | 493,21 | 476,87 |
| Réactivité de la première commande (ms) | 73,63 | 67,09 | 43,64 |
| CPU des processus de rendu (ms par fenêtre) | 460,00 | 310,00 | 850,00 |
| Tâches du thread principal (ms par fenêtre) | 198,31 | 93,70 | 227,23 |
| Calcul de disposition (ms par fenêtre) | 2,88 | 3,37 | 14,16 |
| Recalcul des styles (ms par fenêtre) | 18,19 | 7,51 | 18,91 |
| Exécution de scripts (ms par fenêtre) | 17,92 | 18,58 | 41,48 |
| Tas JavaScript en fin de fenêtre (Mio) | 6,23 | 5,33 | 5,36 |
| P95 des intervalles rAF (ms) | 16,70 | 16,70 | 16,70 |
| Intervalles rAF > 34 ms (médiane par fenêtre) | 0,00 | 0,00 | 0,00 |

La disponibilité initiale inclut la navigation, le chargement du chunk Studio et deux callbacks rAF. Elle est issue d’une observation unique. La charge de rejeu ×4 effectue davantage de transitions et son CPU se compare à celui du même parcours lors d’une future itération. [Méthode](README.md) · [Données brutes](navigateur.json)

## Ressources du bundle

| Ressource Vite | Minifié, kB | Gzip, kB |
|---|---:|---:|
| Historique JS | 570,51 | 186,41 |
| Historique CSS | 29,10 | 6,23 |
| Chunk Studio CSS | 29,72 | 7,64 |
| Commun CSS | 29,69 | 6,37 |
| Chunk Studio JS | 58,30 | 17,28 |
| Commun JS | 572,31 | 187,72 |

Le total CSS/JS minifié requis pour le Studio est inférieur au seuil LOT-01 de 1 Mo hors Monaco. Le chunk commun déclenche encore l’avertissement de 500 kB. [Build](qualification-frontend.txt)

## Contrastes de paires représentatives

| Paire texte / fond uni de référence | Ratio sRGB |
|---|---:|
| Texte principal / surface rehaussée | 14,51:1 |
| Texte secondaire / surface rehaussée | 8,34:1 |
| Cartouche requête / arrêt clair de son dégradé | 12,16:1 |
| Libellé transmission interrompue / surface | 8,51:1 |
| Libellé d’incertitude / surface | 8,81:1 |
| Marqueur événement cyan / texte foncé | 9,89:1 |

Ces calculs portent sur les paires indiquées. Les compositions CSS superposées, les états au survol et la navigation au lecteur d’écran demandent une recette manuelle complète. Les mesures CPU, mémoire et fluidité dans la VM restent **NON_EXÉCUTÉES**.
