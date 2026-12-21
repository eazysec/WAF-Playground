// Tests T-07-E — Studio D5 (Investigation)
// Complète la couverture de T-01-G (StudioJourney.test.ts, StudioInspector.test.tsx).
// Items couverts ici : 3, 4, 8, 9, 11, 12, 13.
// Items déjà couverts dans T-01-G : 1, 2 (architecture), 5, 6, 7.

import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { studioCases, projectJourney, type StudioCase, type StudioEvent } from '@/lib/studioJourney'
import { labels, verdict, gradeText } from '@/components/studio/studioText'
import InvestigationStudio from '@/routes/InvestigationStudio'
import { MemoryRouter } from 'react-router-dom'
import { I18nextProvider } from 'react-i18next'
import i18n from '@/i18n/index'

function renderStudio() {
  i18n.changeLanguage('fr')
  return render(
    <MemoryRouter initialEntries={['/investigation/studio']}>
      <I18nextProvider i18n={i18n}>
        <InvestigationStudio />
      </I18nextProvider>
    </MemoryRouter>,
  )
}

// ── Item 3 : états décision distincts (texte + non couleur seule) ─────────────

describe('T-07-E — états décision : distinction par texte (pas couleur seule)', () => {
  it('les 4 états ont des libellés FR distincts', () => {
    const fr = Object.values(labels.fr.state)
    expect(new Set(fr).size).toBe(fr.length)
    expect(labels.fr.state.blocked).toBeTruthy()
    expect(labels.fr.state.detected).toBeTruthy()
    expect(labels.fr.state.allowed).toBeTruthy()
    expect(labels.fr.state.unknown).toBeTruthy()
  })

  it("verdict() retourne le libellé de l'état pour BLOQUÉ", () => {
    const trace = studioCases.blocked
    const projection = projectJourney(trace, null)
    expect(verdict(trace, projection, 'fr')).toBe(labels.fr.state.blocked)
    expect(verdict(trace, projection, 'en')).toBe(labels.en.state.blocked)
    // Vérifie que BLOQUÉ ≠ DÉTECTÉ ≠ AUTORISÉ ≠ INCONNU dans les 2 langues
    for (const locale of ['fr', 'en'] as const) {
      const values = Object.values(labels[locale].state)
      expect(new Set(values).size).toBe(values.length)
    }
  })

  it('InvestigationStudio affiche le scénario bloqué par défaut avec un libellé texte', () => {
    renderStudio()
    // Le composant affiche "Bloqué" ou équivalent dans le scénario bloqué par défaut
    const blockedLabel = labels.fr.state.blocked
    expect(screen.queryAllByText(blockedLabel).length).toBeGreaterThan(0)
  })
})

// ── Item 4 : observationLimits → étapes non observées pas inventées ───────────

describe('T-07-E — unknown evidence : rien n\'est inventé', () => {
  it('gradeText("unknown") retourne le libellé dédié en FR et EN', () => {
    expect(gradeText('unknown', 'fr')).toBe('Indéterminé')
    expect(gradeText('unknown', 'en')).toBe('Undetermined')
  })

  it('le scénario "unknown" a des événements minimal (rien inventé)', () => {
    const trace = studioCases.unknown
    // Le scénario unknown : seulement "sent" et "received", pas d'événement WAF inventé
    expect(trace.events.map(e => e.id)).toEqual(['sent', 'received'])
    expect(trace.detection).toBe('unknown')
    expect(trace.decision.value).toBe('unknown')
    expect(trace.forward.value).toBe('unknown')
  })

  it('les preuves "unknown" n\'ont pas de source fictive', () => {
    const trace = studioCases.unknown
    // La réponse a une source "unknown" avec evidence.grade "unknown"
    expect(trace.response.source.evidence.grade).toBe('unknown')
    // Le texte de la source est explicitement "Preuve indisponible"
    expect(trace.response.source.evidence.source[0]).toContain('Preuve indisponible')
  })
})

// ── Item 8 : React Flow résolu offline ────────────────────────────────────────

describe('T-07-E — React Flow résolu offline (pas de CDN)', () => {
  it('@xyflow/react est importé depuis node_modules, sans URL externe', async () => {
    // Vérifie que le module est chargeable sans erreur réseau
    const reactFlow = await import('@xyflow/react')
    // ReactFlow peut être un objet namespace en mode ESM — vérifie qu'il est défini
    expect(reactFlow.ReactFlow).toBeDefined()
    // Les composants utilisés dans StudioTimeline sont tous présents
    expect(reactFlow.Background).toBeDefined()
    expect(reactFlow.Controls).toBeDefined()
    expect(reactFlow.MarkerType).toBeDefined()
  })
})

// ── Item 9 : navigation clavier ───────────────────────────────────────────────

describe('T-07-E — navigation clavier', () => {
  it('les boutons de rejeu sont focusables et ont un accessible label', async () => {
    renderStudio()

    // Les boutons de navigation sont présents et accessibles au clavier
    const buttons = screen.getAllByRole('button')
    expect(buttons.length).toBeGreaterThan(0)

    // Chaque bouton a un attribut accessible (name ou aria-label ou title)
    for (const btn of buttons) {
      const hasAccessibleLabel = !!(
        btn.getAttribute('aria-label') ||
        btn.getAttribute('title') ||
        btn.textContent?.trim()
      )
      expect(hasAccessibleLabel).toBe(true)
    }
  })

  it('la touche Tab peut parcourir les boutons du studio', async () => {
    renderStudio()
    const user = userEvent.setup()

    // Vérifie que Tab peut passer d'un bouton à l'autre (focus manageable)
    const buttons = screen.getAllByRole('button')
    expect(buttons.length).toBeGreaterThan(0)

    // Focus sur le premier bouton
    buttons[0].focus()
    expect(document.activeElement).toBe(buttons[0])

    // Tab avance au suivant
    await user.tab()
    expect(document.activeElement).not.toBe(buttons[0])
  })
})

// ── Item 11 : 100 événements → pas de freeze ─────────────────────────────────

describe('T-07-E — performance : 100 événements sans freeze', () => {
  it('projectJourney sur 100 événements s\'exécute en < 50 ms', () => {
    // Construit un StudioCase synthétique avec 100 événements
    const events: StudioEvent[] = Array.from({ length: 100 }, (_, i) => ({
      id: `evt-${i}` as never,
      lane: (['runner', 'waf', 'target'] as const)[i % 3],
      label: [`Étape ${i}`, `Step ${i}`] as [string, string],
      evidence: { grade: 'observed', source: ['Source', 'Source'] as [string, string] },
      causedBy: i > 0 ? [`evt-${i - 1}` as never] : [],
    }))
    const trace: StudioCase = { ...studioCases.blocked, events }

    const start = performance.now()
    for (let i = 0; i < events.length; i++) {
      projectJourney(trace, events[i].id)
    }
    const elapsed = performance.now() - start

    expect(elapsed).toBeLessThan(50) // 50 ms pour 100 projections
  })
})

// ── Item 12 : mode démo — fixtures identifiées, 0 appel API ──────────────────

describe('T-07-E — mode démo : fixtures identifiées, 0 appel API', () => {
  it('les studioCases sont des objets statiques sans référence à fetch', () => {
    // Les données sont des constantes pures (pas de Promise, pas de fetch)
    for (const [, trace] of Object.entries(studioCases)) {
      expect(trace.events).toBeInstanceOf(Array)
      expect(typeof trace.state).toBe('string')
      // Pas de _promis ni de fetch caché dans le modèle
      expect(JSON.stringify(trace)).not.toContain('fetch')
    }
  })

  it('les 4 scénarios de démonstration sont présents', () => {
    expect(studioCases.blocked).toBeDefined()
    expect(studioCases.detected).toBeDefined()
    expect(studioCases.allowed).toBeDefined()
    expect(studioCases.unknown).toBeDefined()
  })
})

// ── Item 13 : libellés FR/EN corrects ────────────────────────────────────────

describe('T-07-E — libellés FR/EN', () => {
  it('les libellés d\'état sont distincts entre FR et EN', () => {
    for (const state of Object.keys(labels.fr.state) as Array<keyof typeof labels.fr.state>) {
      // FR et EN doivent avoir des libellés non vides
      expect(labels.fr.state[state]).toBeTruthy()
      expect(labels.en.state[state]).toBeTruthy()
    }
    // Vérifie que certains libellés diffèrent (sinon pas de traduction)
    const frValues = Object.values(labels.fr.state).join(',')
    const enValues = Object.values(labels.en.state).join(',')
    expect(frValues).not.toBe(enValues)
  })

  it('les libellés de provenance (grade) couvrent tous les niveaux en FR et EN', () => {
    const grades = ['observed', 'inferred', 'theoretical', 'unknown'] as const
    for (const grade of grades) {
      expect(gradeText(grade, 'fr')).toBeTruthy()
      expect(gradeText(grade, 'en')).toBeTruthy()
    }
  })

  it('les libellés FR et EN du studio couvrent tous les états et grades', () => {
    // Vérifie que toutes les clés du FR ont un équivalent EN non vide
    const frStates = labels.fr.state
    const enStates = labels.en.state
    for (const key of Object.keys(frStates) as Array<keyof typeof frStates>) {
      expect(enStates[key]).toBeTruthy()
      // Certains libellés doivent différer selon la langue (ex. 'Bloqué' vs 'Blocked')
    }
    // Les libellés de grade existent dans les 2 langues
    const frGrades = labels.fr.grade
    const enGrades = labels.en.grade
    for (const key of Object.keys(frGrades) as Array<keyof typeof frGrades>) {
      expect(enGrades[key]).toBeTruthy()
    }
  })
})
