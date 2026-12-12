import { useQuery } from '@tanstack/react-query'
import { isPositiveSafeInt } from '../lib/params'
import { ApiError, apiGet } from './client'
import type {
  ChampionshipHistoryResponse,
  ChampionshipPredictionResponse,
  ConstructorStandingsResponse,
  DriverDetail,
  DriverStandingsResponse,
  DriversResponse,
  QualifyingPredictionResponse,
  RaceDetail,
  RacePaceResponse,
  RacePredictionResponse,
  ScheduleResponse,
  SeasonsResponse,
  StandingsHistoryResponse,
  StatusResponse,
  TeammatesResponse,
} from './types'

const STALE_TIME_MS = 5 * 60 * 1000
const MAX_RETRIES = 1
const FIRST_SERVER_ERROR_STATUS = 500
const NETWORK_ERROR_STATUS = 0

type QueryParams = Record<string, string | number | undefined>

function retryTransientErrors(failureCount: number, error: Error): boolean {
  if (!(error instanceof ApiError)) return false
  const isTransient =
    error.status === NETWORK_ERROR_STATUS || error.status >= FIRST_SERVER_ERROR_STATUS
  return isTransient && failureCount < MAX_RETRIES
}

function isPositiveInteger(value: number | undefined): value is number {
  return value !== undefined && isPositiveSafeInt(value)
}

function isOptionalPositiveInteger(value: number | undefined): boolean {
  return value === undefined || isPositiveSafeInt(value)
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
    retry: retryTransientErrors,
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
    isPositiveInteger(year),
  )
}

export function useRace(year: number | undefined, round: number | undefined) {
  return useApiQuery<RaceDetail>(
    ['race', year, round],
    `/api/seasons/${year}/races/${round}`,
    isPositiveInteger(year) && isPositiveInteger(round),
  )
}

export function useDriverStandings(year: number | undefined, round?: number) {
  return useApiQuery<DriverStandingsResponse>(
    ['standings', 'drivers', year, round],
    withQuery(`/api/seasons/${year}/standings/drivers`, { round }),
    isPositiveInteger(year) && isOptionalPositiveInteger(round),
  )
}

export function useConstructorStandings(year: number | undefined, round?: number) {
  return useApiQuery<ConstructorStandingsResponse>(
    ['standings', 'constructors', year, round],
    withQuery(`/api/seasons/${year}/standings/constructors`, { round }),
    isPositiveInteger(year) && isOptionalPositiveInteger(round),
  )
}

export function useStandingsHistory(year: number | undefined) {
  return useApiQuery<StandingsHistoryResponse>(
    ['standings', 'history', year],
    `/api/seasons/${year}/standings/drivers/history`,
    isPositiveInteger(year),
  )
}

export function useDrivers(year: number | undefined) {
  return useApiQuery<DriversResponse>(
    ['drivers', year],
    `/api/seasons/${year}/drivers`,
    isPositiveInteger(year),
  )
}

export function useDriver(year: number | undefined, driverId: string | undefined) {
  return useApiQuery<DriverDetail>(
    ['driver', year, driverId],
    `/api/seasons/${year}/drivers/${driverId}`,
    isPositiveInteger(year) && Boolean(driverId),
  )
}

interface RaceParams {
  season?: number
  round?: number
}

function useRaceEndpoint<T>(endpoint: string, params: RaceParams) {
  return useApiQuery<T>(
    ['predictions', endpoint, params.season, params.round],
    withQuery(`/api/predictions/${endpoint}`, { ...params }),
    isOptionalPositiveInteger(params.season) && isOptionalPositiveInteger(params.round),
  )
}

export function useRacePrediction(params: RaceParams = {}) {
  return useRaceEndpoint<RacePredictionResponse>('race', params)
}

export function useQualifyingPrediction(params: RaceParams = {}) {
  return useRaceEndpoint<QualifyingPredictionResponse>('qualifying', params)
}

export function useTeammates(params: RaceParams = {}) {
  return useRaceEndpoint<TeammatesResponse>('teammates', params)
}

export function useChampionshipPrediction(season?: number) {
  return useApiQuery<ChampionshipPredictionResponse>(
    ['predictions', 'championship', season],
    withQuery('/api/predictions/championship', { season }),
    isOptionalPositiveInteger(season),
  )
}

export function useTitleHistory(season?: number) {
  return useApiQuery<ChampionshipHistoryResponse>(
    ['predictions', 'championship', 'history', season],
    withQuery('/api/predictions/championship/history', { season }),
    isOptionalPositiveInteger(season),
  )
}

export function useRacePace(season: number | undefined, round: number | undefined) {
  return useApiQuery<RacePaceResponse>(
    ['pace', season, round],
    `/api/races/${season}/${round}/pace`,
    isPositiveInteger(season) && isPositiveInteger(round),
  )
}
