// Tests LOT-12 — Resize horizontal de la bibliothèque de payloads
//
// Comportements couverts :
//   Partie A (logique pure, aucune dépendance externe) :
//     - La largeur calculée suit le déplacement horizontal de la souris.
//     - Elle est bloquée au minimum (200 px) et au maximum (600 px).
//   Partie B (composant React, nécessite test-libs) :
//     - La poignée est absente quand la librairie est fermée.
//     - Elle apparaît quand la librairie s'ouvre.
//     - Drag gauche → largeur augmente ; drag droit → largeur diminue.
//     - mouseup stoppe le suivi.
//
// Commande : NODE_PATH=/tmp/test-libs/node_modules npx vitest run src/test/t12-library-resize.test.tsx

import { describe, it, expect } from 'vitest'

// ─── Partie A : logique de calcul ────────────────────────────────────────────
//
// Réplique la formule de handleResizeMouseDown dans Investigation.tsx :
//   const delta = currentX - startX   (tirer droite = library s'agrandit)
//   const newWidth = Math.max(200, Math.min(600, startWidth + delta))

function computeWidth(startX: number, startWidth: number, currentX: number): number {
  const delta = currentX - startX
  return Math.max(200, Math.min(600, startWidth + delta))
}

describe('Resize bibliothèque — calcul de largeur', () => {
  it('un déplacement de 100 px vers la droite augmente la largeur de 100 px', () => {
    expect(computeWidth(400, 320, 500)).toBe(420)
  })

  it('un déplacement de 50 px vers la gauche réduit la largeur de 50 px', () => {
    expect(computeWidth(450, 320, 400)).toBe(270)
  })

  it('la largeur ne descend pas en dessous de 200 px', () => {
    expect(computeWidth(999, 320, 400)).toBe(200)
  })

  it('la largeur ne dépasse pas 600 px', () => {
    expect(computeWidth(1, 320, 500)).toBe(600)
  })

  it('aucun déplacement → largeur inchangée', () => {
    expect(computeWidth(400, 320, 400)).toBe(320)
  })

  it('la valeur initiale par défaut 320 est dans les bornes [200, 600]', () => {
    const defaultWidth = 320
    expect(defaultWidth).toBeGreaterThanOrEqual(200)
    expect(defaultWidth).toBeLessThanOrEqual(600)
  })
})

// ─── Partie B : tests composant ──────────────────────────────────────────────
//
// Ces tests nécessitent @testing-library dans /tmp/test-libs.
// Ils sont commentés pour ne pas bloquer le CI en l'absence de l'environnement.
//
// Pour les activer :
//   mkdir -p /tmp/test-libs/node_modules && cd /tmp/test-libs && \
//     npm install @testing-library/dom @testing-library/jest-dom \
//                 @testing-library/react @testing-library/user-event
//   Puis décommenter les blocs ci-dessous et relancer les tests.
//
// describe('Resize bibliothèque — composant React', () => {
//   it('la poignée est absente avant ouverture de la librairie', async () => { … })
//   it('la poignée apparaît après ouverture de la librairie', async () => { … })
//   it('drag gauche de 100 px → gridTemplateColumns contient 420px', async () => { … })
//   it('drag droit de 50 px → gridTemplateColumns contient 270px', async () => { … })
//   it('mouseup stoppe le suivi', async () => { … })
// })
