import { useQuery } from '@tanstack/react-query'
import { ApiError, apiGet } from './client'
import type {
  ChampionshipPredictionResponse,
  ConstructorStandingsResponse,
  DriverDetail,
  DriverStandingsResponse,
  DriversResponse,
  RaceDetail,
  RacePredictionResponse,
  ScheduleResponse,
  SeasonsResponse,
  StandingsHistoryResponse,
  StatusResponse,
} from './types'

const STALE_TIME_MS = 5 * 60 * 1000
const MAX_RETRIES = 1
const NOT_FOUND = 404

type QueryParams = Record<string, string | number | undefined>

function retryUnlessNotFound(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status === NOT_FOUND) return false
  return failureCount < MAX_RETRIES
}

function withQuery(path: string, params: QueryParams): string {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params)) {
    if (value !== undefined) query.set(name, String(value))
  }
  const text = query.toString()
  return text ? `${path}?${text}` : path
}

function useApiQuery<T>(key: readonly unknown[], path: string, enabled = true) {
  return useQuery({
    queryKey: key,
    queryFn: ({ signal }) => apiGet<T>(path, signal),
    enabled,
    staleTime: STALE_TIME_MS,
    retry: retryUnlessNotFound,
  })
}

export function useStatus() {
  return useApiQuery<StatusResponse>(['status'], '/api/status')
}

export function useSeasons() {
  return useApiQuery<SeasonsResponse>(['seasons'], '/api/seasons')
}

export function useSchedule(year: number | undefined) {
  return useApiQuery<ScheduleResponse>(
    ['schedule', year],
    `/api/seasons/${year}/schedule`,
    year !== undefined,
  )
}

export function useRace(year: number | undefined, round: number | undefined) {
  return useApiQuery<RaceDetail>(
    ['race', year, round],
    `/api/seasons/${year}/races/${round}`,
    year !== undefined && round !== undefined,
  )
}

export function useDriverStandings(year: number | undefined, round?: number) {
  return useApiQuery<DriverStandingsResponse>(
    ['standings', 'drivers', year, round],
    withQuery(`/api/seasons/${year}/standings/drivers`, { round }),
    year !== undefined,
  )
}

export function useConstructorStandings(year: number | undefined, round?: number) {
  return useApiQuery<ConstructorStandingsResponse>(
    ['standings', 'constructors', year, round],
    withQuery(`/api/seasons/${year}/standings/constructors`, { round }),
    year !== undefined,
  )
}

export function useStandingsHistory(year: number | undefined) {
  return useApiQuery<StandingsHistoryResponse>(
    ['standings', 'history', year],
    `/api/seasons/${year}/standings/drivers/history`,
    year !== undefined,
  )
}

export function useDrivers(year: number | undefined) {
  return useApiQuery<DriversResponse>(
    ['drivers', year],
    `/api/seasons/${year}/drivers`,
    year !== undefined,
  )
}

export function useDriver(year: number | undefined, driverId: string | undefined) {
  return useApiQuery<DriverDetail>(
    ['driver', year, driverId],
    `/api/seasons/${year}/drivers/${driverId}`,
    year !== undefined && driverId !== undefined,
  )
}

export function useRacePrediction(params: { season?: number; round?: number } = {}) {
  return useApiQuery<RacePredictionResponse>(
    ['predictions', 'race', params.season, params.round],
    withQuery('/api/predictions/race', params),
  )
}

export function useChampionshipPrediction(season?: number) {
  return useApiQuery<ChampionshipPredictionResponse>(
    ['predictions', 'championship', season],
    withQuery('/api/predictions/championship', { season }),
  )
}
