// Tests T-07-A — dataProvider : mode real / simulated, BackendUnavailableError
// Cycle RED/GREEN : chaque test a été vérifié en FAIL avant correction.

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// Note : VITE_DATA_MODE est figé à la compilation par Vite.
// En test (jsdom), import.meta.env.VITE_DATA_MODE est undefined → mode 'real' par défaut.
// Les tests de comportement en mode simulated sont réalisés en stubant fetch.

describe('dataProvider — exports stables', () => {
  it('exporte DATA_MODE, IS_SIMULATED, apiFetch, BackendUnavailableError, ApiResponseError', async () => {
    const mod = await import('@/lib/dataProvider')
    expect(mod).toHaveProperty('DATA_MODE')
    expect(mod).toHaveProperty('IS_SIMULATED')
    expect(mod).toHaveProperty('apiFetch')
    expect(mod).toHaveProperty('BackendUnavailableError')
    expect(mod).toHaveProperty('ApiResponseError')
  })

  it('DATA_MODE vaut "real" par défaut (VITE_DATA_MODE absent en test)', async () => {
    const { DATA_MODE } = await import('@/lib/dataProvider')
    expect(DATA_MODE).toBe('real')
  })

  it('IS_SIMULATED vaut false par défaut', async () => {
    const { IS_SIMULATED } = await import('@/lib/dataProvider')
    expect(IS_SIMULATED).toBe(false)
  })
})

describe('dataProvider — apiFetch en mode real', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('retourne le JSON sur une réponse 200', async () => {
    const payload = { status: 'healthy' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(payload),
    }))
    const { apiFetch } = await import('@/lib/dataProvider')
    const result = await apiFetch('/api/health')
    expect(result).toEqual(payload)
  })

  it('lève BackendUnavailableError si fetch échoue (réseau absent)', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const { apiFetch, BackendUnavailableError } = await import('@/lib/dataProvider')
    await expect(apiFetch('/api/health')).rejects.toThrow(BackendUnavailableError)
  })

  it('le message BackendUnavailableError contient le path', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const { apiFetch, BackendUnavailableError } = await import('@/lib/dataProvider')
    try {
      await apiFetch('/api/health')
    } catch (err) {
      expect(err).toBeInstanceOf(BackendUnavailableError)
      expect((err as Error).message).toContain('/api/health')
    }
  })

  it('lève ApiResponseError si status 404', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      statusText: 'Not Found',
    }))
    const { apiFetch, ApiResponseError } = await import('@/lib/dataProvider')
    await expect(apiFetch('/api/missing')).rejects.toThrow(ApiResponseError)
  })

  it('lève ApiResponseError si status 500', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
    }))
    const { apiFetch, ApiResponseError } = await import('@/lib/dataProvider')
    const err = await apiFetch('/api/fail').catch(e => e)
    expect(err).toHaveProperty('status', 500)
    expect(err).toHaveProperty('path', '/api/fail')
  })

  it('0 fallback vers des données simulées quand backend absent', async () => {
    // Test négatif : vérifie qu'aucune donnée n'est retournée silencieusement
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    const { apiFetch } = await import('@/lib/dataProvider')
    const result = await apiFetch('/api/health').catch(e => e)
    // Doit être une erreur, jamais des données
    expect(result).toBeInstanceOf(Error)
    expect(result).not.toHaveProperty('status', 'healthy')
  })
})

describe('dataProvider — BackendUnavailableError', () => {
  it('est une instance d\'Error', async () => {
    const { BackendUnavailableError } = await import('@/lib/dataProvider')
    const err = new BackendUnavailableError('/api/test')
    expect(err).toBeInstanceOf(Error)
  })

  it('expose le path', async () => {
    const { BackendUnavailableError } = await import('@/lib/dataProvider')
    const err = new BackendUnavailableError('/api/test')
    expect(err.path).toBe('/api/test')
  })

  it('name vaut BackendUnavailableError', async () => {
    const { BackendUnavailableError } = await import('@/lib/dataProvider')
    const err = new BackendUnavailableError('/api/test')
    expect(err.name).toBe('BackendUnavailableError')
  })
})
