import { renderHook, act } from '@testing-library/react'
import { vi, it, expect, describe, beforeEach, afterEach } from 'vitest'
import { usePolling, BACKOFF_INITIAL_MS } from '@/hooks/usePolling'

function setVisibility(s: 'visible' | 'hidden') {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => s })
}

describe('debug', () => {
  beforeEach(() => { setVisibility('visible'); vi.useRealTimers() })
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); setVisibility('visible') })

  it('stable onData ref avoids extra poll', async () => {
    vi.useFakeTimers()
    try {
      let resolveSecondFetch!: (v: { ok: boolean; json: () => Promise<unknown> }) => void
      const secondFetchPromise = new Promise<{ ok: boolean; json: () => Promise<unknown> }>(
        (resolve) => { resolveSecondFetch = resolve },
      )
      let calls = 0
      vi.stubGlobal('fetch', vi.fn().mockImplementation(() => {
        calls++
        console.log('FETCH CALL', calls)
        if (calls === 1) return Promise.reject(new Error('err'))
        if (calls === 2) return secondFetchPromise
        return new Promise(() => {})
      }))

      const onData = vi.fn() // stable reference
      const { result } = renderHook(() =>
        usePolling({ url: '/api/test', isRunning: false, onData }),
      )
      console.log('after renderHook: calls=', calls)
      expect(calls).toBe(1)

      await act(async () => { await vi.advanceTimersByTimeAsync(BACKOFF_INITIAL_MS) })
      console.log('after advance: calls=', calls, 'pollingStatus=', result.current?.pollingStatus)
      expect(calls).toBe(2)
      expect(result.current.pollingStatus).toBe('backoff')
      expect(result.current.backoffDelay).toBe(BACKOFF_INITIAL_MS)
    } finally {
      vi.useRealTimers()
    }
  }, 10000)
})
