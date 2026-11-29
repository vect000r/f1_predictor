import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiGet } from './client'

function stubFetch(implementation: () => Promise<Response>) {
  const fetchMock = vi.fn(implementation)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('apiGet', () => {
  it('returns the parsed JSON and asks for JSON', async () => {
    const fetchMock = stubFetch(async () => Response.json({ ok: true }))

    await expect(apiGet<{ ok: boolean }>('/api/status')).resolves.toEqual({ ok: true })

    expect(fetchMock).toHaveBeenCalledWith('/api/status', {
      headers: { Accept: 'application/json' },
      signal: undefined,
    })
  })

  it('throws an ApiError with the status and no response body in the message', async () => {
    stubFetch(async () => new Response('secret-body-text', { status: 404 }))

    const error = await apiGet('/api/seasons/1/schedule').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(404)
    expect((error as ApiError).message).not.toContain('secret-body-text')
  })

  it('throws an ApiError with status 0 on a network failure', async () => {
    stubFetch(async () => {
      throw new TypeError('Failed to fetch')
    })

    const error = await apiGet('/api/status').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(0)
  })

  it('lets an aborted request through unchanged', async () => {
    const abortError = new DOMException('Aborted', 'AbortError')
    stubFetch(async () => {
      throw abortError
    })

    await expect(apiGet('/api/status')).rejects.toBe(abortError)
  })
})
