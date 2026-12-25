// src/frontend/src/lib/dataProvider.ts — Abstraction fournisseur de données (T-07-A)
//
// VITE_DATA_MODE=real|simulated, injecté au build uniquement (pas de runtime switch).
// Mode real + backend absent → erreur explicite BackendUnavailableError.
// 0 fallback silencieux vers les données simulées, jamais.

/** Mode de données actif, figé à la compilation par Vite. */
export const DATA_MODE: 'real' | 'simulated' =
  import.meta.env.VITE_DATA_MODE === 'simulated' ? 'simulated' : 'real'

/** true si le build cible le mode démonstration autonome. */
export const IS_SIMULATED = DATA_MODE === 'simulated'

// Vérification de cohérence (valeur inattendue = erreur de configuration explicite)
if (
  import.meta.env.VITE_DATA_MODE !== undefined &&
  import.meta.env.VITE_DATA_MODE !== 'real' &&
  import.meta.env.VITE_DATA_MODE !== 'simulated'
) {
  throw new Error(
    `VITE_DATA_MODE invalide : "${import.meta.env.VITE_DATA_MODE}". Valeurs acceptées : real | simulated.`,
  )
}

/** Erreur levée quand le backend est absent ou inaccessible en mode real. */
export class BackendUnavailableError extends Error {
  readonly path: string
  constructor(path: string, cause?: unknown) {
    super(`Backend absent ou inaccessible : ${path}`)
    this.name = 'BackendUnavailableError'
    this.path = path
    this.cause = cause
  }
}

/** Erreur levée quand la réponse HTTP est un échec (status >= 400). */
export class ApiResponseError extends Error {
  readonly status: number
  readonly statusText: string
  readonly path: string
  constructor(path: string, status: number, statusText: string) {
    super(`API ${path} : ${status} ${statusText}`)
    this.name = 'ApiResponseError'
    this.path = path
    this.status = status
    this.statusText = statusText
  }
}

/**
 * Effectue un appel API vers le backend.
 *
 * - Interdit en mode simulated : lève une erreur immédiate.
 * - En mode real : lève BackendUnavailableError si le réseau échoue.
 * - En mode real : lève ApiResponseError si status >= 400.
 * - Ne bascule jamais silencieusement vers les données simulées.
 */
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  if (IS_SIMULATED) {
    throw new Error(
      `apiFetch interdit en mode simulated. Utilisez getFixture() pour : ${path}`,
    )
  }

  let res: Response
  try {
    res = await fetch(path, init)
  } catch (err) {
    throw new BackendUnavailableError(path, err)
  }

  if (!res.ok) {
    throw new ApiResponseError(path, res.status, res.statusText)
  }

  return res.json() as Promise<T>
}
