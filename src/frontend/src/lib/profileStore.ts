// src/frontend/src/lib/profileStore.ts — Stockage de l'espace de travail (F54)
//
// Persiste le profil actif ('experimentation' | 'administration') dans localStorage.
// Tolère l'absence de localStorage (mode privé, navigateur restreint) : retourne
// 'experimentation' en lecture et ne lève aucune exception en écriture.

export type WorkspaceProfile = 'experimentation' | 'administration'

const STORAGE_KEY = 'waf-workspace-profile'
const VALID: ReadonlySet<string> = new Set(['experimentation', 'administration'])

/** Lit le profil depuis localStorage. Retourne 'experimentation' si absent ou invalide. */
export function readProfile(): WorkspaceProfile {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw !== null && VALID.has(raw)) {
      return raw as WorkspaceProfile
    }
  } catch {
    // localStorage indisponible (mode privé, etc.)
  }
  return 'experimentation'
}

/** Persiste le profil dans localStorage. Ne lève aucune exception. */
export function writeProfile(profile: WorkspaceProfile): void {
  try {
    localStorage.setItem(STORAGE_KEY, profile)
  } catch {
    // localStorage indisponible — l'état reste en mémoire via le contexte React
  }
}
