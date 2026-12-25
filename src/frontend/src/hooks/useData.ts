// src/frontend/src/hooks/useData.ts — Hook générique de données (T-07-B)
// En mode simulated : retourne la fixture directement, 0 appel réseau.
// En mode real : appelle apiFetch, lève BackendUnavailableError si backend absent.
// 0 fallback silencieux vers les données simulées, jamais.

import { useEffect, useState } from 'react'
import { IS_SIMULATED, apiFetch, BackendUnavailableError } from '@/lib/dataProvider'

export type DataState<T> =
  | { status: 'loading' }
  | { status: 'ok'; data: T }
  | { status: 'error'; message: string; unavailable?: boolean }

/** Charge une URL API ou retourne la fixture en mode simulated. */
export function useData<T>(
  path: string,
  fixture: T | null,
  options?: { skip?: boolean },
): DataState<T> {
  const [state, setState] = useState<DataState<T>>({ status: 'loading' })

  useEffect(() => {
    if (options?.skip) return

    if (IS_SIMULATED) {
      if (fixture === null) {
        setState({ status: 'error', message: `Aucune fixture pour : ${path}` })
      } else {
        setState({ status: 'ok', data: fixture })
      }
      return
    }

    let cancelled = false

    apiFetch<T>(path)
      .then((data) => {
        if (!cancelled) setState({ status: 'ok', data })
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          const unavailable = err instanceof BackendUnavailableError
          setState({
            status: 'error',
            message: err instanceof Error ? err.message : String(err),
            unavailable,
          })
        }
      })

    return () => { cancelled = true }
  }, [path, fixture, options?.skip])

  return state
}
