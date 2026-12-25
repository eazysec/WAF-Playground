// src/frontend/src/lib/session.ts — Identifiant de session apprenant
//
// Génère un UUID stable par navigateur/profil, stocké en localStorage.
// Utilisé pour isoler les campagnes de chaque apprenant sur une VM partagée.

const STORAGE_KEY = 'waf_learner_session'

export function getOrCreateSessionId(): string {
  const existing = localStorage.getItem(STORAGE_KEY)
  if (existing) return existing
  const id = crypto.randomUUID()
  localStorage.setItem(STORAGE_KEY, id)
  return id
}
