import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  useChampionshipPrediction,
  useConstructorStandings,
  useDriver,
  useDriverStandings,
  useDrivers,
  useQualifyingPrediction,
  useRace,
  useRacePace,
  useRacePrediction,
  useSchedule,
  useSeasons,
  useStandingsHistory,
  useStatus,
  useTeammates,
  useTitleHistory,
} from './queries'

function jsonStatus(status: number) {
  return async () => Response.json({ marker: 1 }, { status })
}

function stubFetch(respond: () => Promise<Response> = jsonStatus(200)) {
  const fetchMock = vi.fn(respond)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const retriedFailures: [string, () => Promise<Response>][] = [
  ['a network error', () => Promise.reject(new TypeError('Failed to fetch'))],
  ['a 500', jsonStatus(500)],
  ['a 503', jsonStatus(503)],
]

const finalFailures: [string, () => Promise<Response>][] = [
  ['a 400', jsonStatus(400)],
  ['a 404', jsonStatus(404)],
  ['a 422', jsonStatus(422)],
  [
    'a 2xx response that is not JSON',
    async () =>
      new Response('<html>SECRET-MARKER</html>', {
        status: 200,
        headers: { 'Content-Type': 'text/html' },
      }),
  ],
]

const invalidParams: [string, () => { fetchStatus: string }][] = [
  ['a NaN year', () => useSchedule(Number.NaN)],
  ['a fractional year', () => useSchedule(2031.5)],
  ['an oversized year', () => useSchedule(Number('12345678901234567890'))],
  ['a zero round', () => useRace(2031, 0)],
  ['a NaN round', () => useRace(2031, Number.NaN)],
  ['a NaN standings round', () => useDriverStandings(2031, Number.NaN)],
  ['a negative prediction season', () => useChampionshipPrediction(-1)],
  ['an empty driver id', () => useDriver(2031, '')],
  ['a zero pace round', () => useRacePace(2031, 0)],
  ['a missing pace season', () => useRacePace(undefined, 4)],
  ['a negative title history season', () => useTitleHistory(-1)],
]

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

afterEach(() => {
  vi.unstubAllGlobals()
})

const endpoints: [string, () => unknown, string][] = [
  ['useStatus', () => useStatus(), '/api/status'],
  ['useSeasons', () => useSeasons(), '/api/seasons'],
  ['useSchedule', () => useSchedule(2031), '/api/seasons/2031/schedule'],
  ['useRace', () => useRace(2031, 4), '/api/seasons/2031/races/4'],
  ['useDriverStandings', () => useDriverStandings(2031), '/api/seasons/2031/standings/drivers'],
  [
    'useDriverStandings with a round',
    () => useDriverStandings(2031, 4),
    '/api/seasons/2031/standings/drivers?round=4',
  ],
  [
    'useConstructorStandings',
    () => useConstructorStandings(2031, 4),
    '/api/seasons/2031/standings/constructors?round=4',
  ],
  [
    'useStandingsHistory',
    () => useStandingsHistory(2031),
    '/api/seasons/2031/standings/drivers/history',
  ],
  ['useDrivers', () => useDrivers(2031), '/api/seasons/2031/drivers'],
  ['useDriver', () => useDriver(2031, 'some_driver'), '/api/seasons/2031/drivers/some_driver'],
  ['useRacePrediction', () => useRacePrediction(), '/api/predictions/race'],
  ['useQualifyingPrediction', () => useQualifyingPrediction(), '/api/predictions/qualifying'],
  [
    'useTeammates with params',
    () => useTeammates({ season: 2031, round: 4 }),
    '/api/predictions/teammates?season=2031&round=4',
  ],
  [
    'useRacePrediction with params',
    () => useRacePrediction({ season: 2031, round: 4 }),
    '/api/predictions/race?season=2031&round=4',
  ],
  [
    'useChampionshipPrediction',
    () => useChampionshipPrediction(2031),
    '/api/predictions/championship?season=2031',
  ],
  [
    'useTitleHistory',
    () => useTitleHistory(2031),
    '/api/predictions/championship/history?season=2031',
  ],
  ['useTitleHistory without a season', () => useTitleHistory(), '/api/predictions/championship/history'],
  ['useRacePace', () => useRacePace(2031, 4), '/api/races/2031/4/pace'],
]

describe('query hooks', () => {
  it.each(endpoints)('%s requests the right URL', async (_name, useHook, url) => {
    const fetchMock = stubFetch()

    const { result } = renderHook(() => useHook(), { wrapper })

    await waitFor(() => expect((result.current as { isSuccess: boolean }).isSuccess).toBe(true))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(fetchMock).toHaveBeenCalledWith(url, expect.objectContaining({ headers: expect.anything() }))
  })

  it('stays disabled while a required param is missing', async () => {
    const fetchMock = stubFetch()

    const { result } = renderHook(() => useRace(2031, undefined), { wrapper })

    expect(result.current.fetchStatus).toBe('idle')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it.each(invalidParams)('makes no request for %s', (_name, useHook) => {
    const fetchMock = stubFetch()

    const { result } = renderHook(() => useHook(), { wrapper })

    expect(result.current.fetchStatus).toBe('idle')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it.each(retriedFailures)('retries %s once', async (_name, respond) => {
    const fetchMock = stubFetch(respond)

    const { result } = renderHook(() => useSchedule(2031), { wrapper })

    await waitFor(() => expect(result.current.isError).toBe(true))
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it.each(finalFailures)('does not retry %s', async (_name, respond) => {
    const fetchMock = stubFetch(respond)

    const { result } = renderHook(() => useSchedule(2031), { wrapper })

    await waitFor(() => expect(result.current.isError).toBe(true))
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})
