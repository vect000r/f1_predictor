import type {
  ChampionshipPredictionResponse,
  DriverRef,
  DriverStandingRow,
  DriverStandingsResponse,
  RaceSummary,
  ScheduleResponse,
  StatusResponse,
} from '../api/types'
import { formatDate, formatPoints } from './format'

export interface HeadlineSources {
  status?: StatusResponse
  standings?: DriverStandingsResponse
  schedule?: ScheduleResponse
  championship?: ChampionshipPredictionResponse
}

export interface Headlines {
  kicker: string
  headline: string
  emphasis: string
  lede: string | null
}

const FALLBACK: Headlines = {
  kicker: 'The championship',
  headline: 'The championship,',
  emphasis: 'race by race.',
  lede: null,
}
const NO_DATA_LEDE = 'No data yet. The first sync is still running.'

function fullName({ given_name, family_name }: DriverRef): string {
  return `${given_name} ${family_name}`
}

function count(amount: number, noun: string): string {
  return `${formatPoints(amount)} ${noun}${amount === 1 ? '' : 's'}`
}

export function scheduledRaces(schedule: ScheduleResponse | undefined): RaceSummary[] {
  return schedule?.races.filter((race) => race.status !== 'cancelled') ?? []
}

function preSeason(season: number, schedule: ScheduleResponse | undefined): Headlines {
  const kicker = `Season ${season} · Pre-season`
  const races = scheduledRaces(schedule)
  if (races.length === 0) {
    return { kicker, headline: `Season ${season}`, emphasis: 'is about to begin.', lede: null }
  }
  const [opener] = races
  return {
    kicker,
    headline: `Season ${season} opens at`,
    emphasis: `${opener.name}.`,
    lede: `${count(races.length, 'race')} on the calendar, starting ${formatDate(opener.date)}.`,
  }
}

function marginEmphasis(leader: DriverStandingRow, second: DriverStandingRow | undefined): string {
  if (second === undefined) return 'the championship.'
  const margin = leader.points - second.points
  return margin > 0 ? `by ${count(margin, 'point')}.` : 'level on points.'
}

function projection(
  season: number,
  championship: ChampionshipPredictionResponse | undefined,
): string {
  if (championship?.state !== 'projected' || championship.season !== season) return ''
  const favourite = championship.entries[0]
  if (favourite === undefined) return ''
  return ` The model projects ${fullName(favourite.driver)} to finish on ${count(Math.round(favourite.projected_points), 'point')}.`
}

function inSeason(
  season: number,
  round: number | null,
  [leader, second]: DriverStandingRow[],
  championship: ChampionshipPredictionResponse | undefined,
): Headlines {
  const after = round === null ? '' : ` after round ${round}`
  const kicker = round === null ? `Season ${season}` : `Season ${season} · After round ${round}`
  if (leader === undefined) {
    return { kicker, headline: `Season ${season}`, emphasis: 'is under way.', lede: null }
  }
  const chasing =
    second === undefined
      ? ''
      : `, ahead of ${fullName(second.driver)} on ${formatPoints(second.points)}`
  return {
    kicker,
    headline: `${leader.driver.family_name} leads`,
    emphasis: marginEmphasis(leader, second),
    lede: `${fullName(leader.driver)} had ${count(leader.points, 'point')}${after}${chasing}.${projection(season, championship)}`,
  }
}

function finalSeason(
  season: number,
  [leader, second]: DriverStandingRow[],
  schedule: ScheduleResponse | undefined,
): Headlines {
  const kicker = `Season ${season} · Final`
  if (leader === undefined) {
    return { kicker, headline: `Season ${season}`, emphasis: 'is complete.', lede: null }
  }
  const rounds = scheduledRaces(schedule).length
  const span = rounds === 0 ? '' : ` from ${count(rounds, 'round')}`
  const chasing =
    second === undefined
      ? ''
      : ` ${fullName(second.driver)} finished second on ${formatPoints(second.points)}.`
  return {
    kicker,
    headline: `${leader.driver.family_name} took the title`,
    emphasis: marginEmphasis(leader, second),
    lede: `${fullName(leader.driver)} finished on ${count(leader.points, 'point')}, with ${count(leader.wins, 'win')}${span}.${chasing}`,
  }
}

export function buildHeadlines({
  status,
  standings,
  schedule,
  championship,
}: HeadlineSources): Headlines {
  if (status === undefined) return FALLBACK
  const { season, phase, latest_completed_round } = status
  if (season === null) return { ...FALLBACK, lede: NO_DATA_LEDE }
  if (phase === 'pre_season') return preSeason(season, schedule)
  const rows = standings?.season === season ? standings.standings : []
  const decided =
    phase === 'off_season' || (championship?.state === 'final' && championship.season === season)
  if (decided) return finalSeason(season, rows, schedule)
  return inSeason(season, latest_completed_round, rows, championship)
}
