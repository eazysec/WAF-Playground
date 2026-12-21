// src/frontend/src/hooks/usePolling.ts — Polling adaptatif (T-07-D, A-07-3)
//
// - Polling 2 s si run RUNNING, 10 s sinon
// - Page Visibility API : suspend quand onglet masqué, reprend à la réactivation
// - AbortController : annule la requête précédente avant le cycle suivant (0 concurrent)
// - Backoff exponentiel borné en cas d'erreur (2 s → 4 → 8 → plafond 30 s)
//   Réinitialisation du backoff à la réussite
// - Reconnexion navigateur : reprend depuis l'état courant, sans relancer la campagne

import { useCallback, useEffect, useRef, useState } from 'react'

export const POLL_INTERVAL_RUNNING_MS = 2_000
export const POLL_INTERVAL_IDLE_MS = 10_000
export const BACKOFF_INITIAL_MS = 2_000
export const BACKOFF_MAX_MS = 30_000

export type PollingStatus = 'active' | 'paused' | 'backoff' | 'stopped'

interface UsePollingOptions<T> {
  url: string
  isRunning: boolean
  enabled?: boolean
  onData: (data: T) => void
  onError?: (err: Error) => void
}

interface UsePollingResult {
  pollingStatus: PollingStatus
  backoffDelay: number
  lastRefresh: Date | null
}

export function usePolling<T>({
  url,
  isRunning,
  enabled = true,
  onData,
  onError,
}: UsePollingOptions<T>): UsePollingResult {
  const [pollingStatus, setPollingStatus] = useState<PollingStatus>('active')
  const [backoffDelay, setBackoffDelay] = useState(0)
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null)

  const abortRef = useRef<AbortController | null>(null)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const backoffRef = useRef(0)
  const enabledRef = useRef(enabled)
  const urlRef = useRef(url)
  const isRunningRef = useRef(isRunning)

  // Synchronise les refs avec les props pour éviter les stale closures
  useEffect(() => { enabledRef.current = enabled }, [enabled])
  useEffect(() => { urlRef.current = url }, [url])
  useEffect(() => { isRunningRef.current = isRunning }, [isRunning])

  const poll = useCallback(async () => {
    if (!enabledRef.current) return
    if (document.visibilityState === 'hidden') {
      setPollingStatus('paused')
      return
    }

    // Annule la requête précédente avant de lancer la suivante (0 concurrent)
    if (abortRef.current) {
      abortRef.current.abort()
    }
    abortRef.current = new AbortController()

    setPollingStatus(backoffRef.current > 0 ? 'backoff' : 'active')

    try {
      const res = await fetch(urlRef.current, { signal: abortRef.current.signal })
      if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
      const data: T = await res.json()
      onData(data)
      setLastRefresh(new Date())
      // Réinitialise le backoff à la réussite
      backoffRef.current = 0
      setBackoffDelay(0)
      setPollingStatus('active')
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') return
      if (err instanceof Error) onError?.(err)
      // Backoff exponentiel borné
      const next = backoffRef.current === 0
        ? BACKOFF_INITIAL_MS
        : Math.min(backoffRef.current * 2, BACKOFF_MAX_MS)
      backoffRef.current = next
      setBackoffDelay(next)
      setPollingStatus('backoff')
    }

    // Planifie le cycle suivant
    const delay = backoffRef.current > 0
      ? backoffRef.current
      : (isRunningRef.current ? POLL_INTERVAL_RUNNING_MS : POLL_INTERVAL_IDLE_MS)
    timerRef.current = setTimeout(poll, delay)
  }, [onData, onError])

  useEffect(() => {
    if (!enabled) {
      setPollingStatus('stopped')
      return
    }

    // Démarre le polling immédiatement
    poll()

    // Page Visibility API : suspend/reprend
    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        // Reprend le polling depuis l'état courant (sans relancer la campagne)
        setPollingStatus('active')
        if (timerRef.current) clearTimeout(timerRef.current)
        poll()
      } else {
        setPollingStatus('paused')
        if (timerRef.current) clearTimeout(timerRef.current)
        if (abortRef.current) abortRef.current.abort()
      }
    }

    document.addEventListener('visibilitychange', handleVisibility)

    return () => {
      document.removeEventListener('visibilitychange', handleVisibility)
      if (timerRef.current) clearTimeout(timerRef.current)
      if (abortRef.current) abortRef.current.abort()
      setPollingStatus('stopped')
    }
  }, [enabled, poll])

  return { pollingStatus, backoffDelay, lastRefresh }
}
