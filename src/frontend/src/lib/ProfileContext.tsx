// src/frontend/src/lib/ProfileContext.tsx — Contexte espace de travail (F54)
//
// Fournit { profile, toggleProfile } à l'arbre de composants.
// La valeur initiale est lue depuis localStorage (via profileStore).
// Chaque basculement écrit en localStorage avant de mettre à jour le state.

import { createContext, useContext, useState, type ReactNode } from 'react'
import { type WorkspaceProfile, readProfile, writeProfile } from './profileStore'

interface ProfileContextValue {
  profile: WorkspaceProfile
  toggleProfile: () => void
}

const ProfileContext = createContext<ProfileContextValue | null>(null)

export function ProfileProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<WorkspaceProfile>(readProfile)

  function toggleProfile() {
    setProfile((current) => {
      const next: WorkspaceProfile =
        current === 'experimentation' ? 'administration' : 'experimentation'
      writeProfile(next)
      return next
    })
  }

  return (
    <ProfileContext.Provider value={{ profile, toggleProfile }}>
      {children}
    </ProfileContext.Provider>
  )
}

/** Hook pour consommer le profil actif dans n'importe quel composant enfant de ProfileProvider. */
export function useProfile(): ProfileContextValue {
  const ctx = useContext(ProfileContext)
  if (ctx === null) {
    throw new Error('useProfile doit être appelé dans un enfant de ProfileProvider')
  }
  return ctx
}
