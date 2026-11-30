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

  it.each([
    ['a non-2xx response', async () => new Response('', { status: 503 })],
    ['a network failure', () => Promise.reject(new TypeError('Failed to fetch'))],
    ['a body that is not JSON', async () => new Response('not json', { status: 200 })],
  ])('keeps the query string out of the message for %s', async (_name, respond) => {
    stubFetch(respond)

    const error = await apiGet('/api/predictions/race?season=2031&round=4').catch(
      (caught: unknown) => caught,
    )

    const { message } = error as ApiError
    expect(message).toContain('/api/predictions/race')
    for (const leaked of ['?', 'season=', '2031']) expect(message).not.toContain(leaked)
  })

  it('lets an aborted request through unchanged', async () => {
    const abortError = new DOMException('Aborted', 'AbortError')
    stubFetch(async () => {
      throw abortError
    })

    await expect(apiGet('/api/status')).rejects.toBe(abortError)
  })

  it('throws an ApiError without any body text when a 2xx body is not JSON', async () => {
    stubFetch(
      async () =>
        new Response('<html>SECRET-MARKER</html>', {
          status: 200,
          headers: { 'Content-Type': 'text/html' },
        }),
    )

    const error = await apiGet('/api/seasons/2031/schedule?round=4').catch(
      (caught: unknown) => caught,
    )

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(200)
    expect((error as ApiError).message).toBe('Invalid JSON from /api/seasons/2031/schedule')
    expect((error as ApiError).cause).toBeUndefined()
    expect(String(error)).not.toContain('SECRET-MARKER')
    expect(String(error)).not.toContain('<html>')
  })
})
