import { Link, useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useSchedule, useStatus } from '../api/queries'
import type { RaceSummary } from '../api/types'
import RaceStatusBadge from '../components/RaceStatusBadge'
import SeasonSelect from '../components/SeasonSelect'
import Kicker from '../components/editorial/Kicker'
import Reveal from '../components/motion/Reveal'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { formatDate, formatDateTime } from '../lib/format'
import { parsePositiveIntParam } from '../lib/params'

const SEASON_PARAM = 'season'
const NOT_FOUND_STATUS = 404
const PAGE_TITLE = 'The calendar'
const REVEAL_STAGGER_SECONDS = 0.2

function raceDateLabel(race: RaceSummary): string {
  const raceSession = race.sessions.find((session) => session.kind === 'race')
  return raceSession?.starts_at ? formatDateTime(raceSession.starts_at) : formatDate(race.date)
}

function circuitLabel(race: RaceSummary): string {
  const { name, locality, country } = race.circuit
  const place = [locality, country].filter(Boolean).join(', ')
  return place || name
}

interface ScheduleRowProps {
  season: number
  race: RaceSummary
  isNext: boolean
}

function ScheduleRow({ season, race, isNext }: ScheduleRowProps) {
  const nameClass = race.status === 'cancelled' ? 'line-through' : ''
  return (
    <li
      aria-current={isNext ? 'true' : undefined}
      className="grid grid-cols-[3rem_1fr] gap-x-4 border-b border-dotted border-jet/40 py-4 md:grid-cols-[4rem_1fr_auto]"
    >
      <span className="font-display text-[32px] font-black leading-none text-pennred tabular-nums">
        {race.round}
      </span>
      <div>
        {isNext && <Kicker>Next</Kicker>}
        <h2 className="text-[22px] font-bold leading-tight">
          <Link
            to={`/races/${season}/${race.round}`}
            className={`hover:text-pennred ${nameClass}`}
          >
            {race.name}
          </Link>
          {race.has_sprint && (
            <span className="ml-2 border border-caramel px-1 align-middle font-sans text-[11px] font-semibold uppercase tracking-[0.2em]">
              Sprint
            </span>
          )}
        </h2>
        <p>{circuitLabel(race)}</p>
      </div>
      <div className="col-start-2 flex flex-wrap items-center gap-3 md:col-start-3 md:flex-col md:items-end md:gap-1">
        <span className="tabular-nums">{raceDateLabel(race)}</span>
        <RaceStatusBadge status={race.status} />
      </div>
    </li>
  )
}

interface SeasonScheduleProps {
  season: number
}

function SeasonSchedule({ season }: SeasonScheduleProps) {
  const schedule = useSchedule(season)
  if (schedule.isPending) return <Loading />
  if (schedule.isError) {
    const notFound =
      schedule.error instanceof ApiError && schedule.error.status === NOT_FOUND_STATUS
    return <ErrorMessage message={notFound ? 'Season not found.' : undefined} />
  }
  if (schedule.data.races.length === 0)
    return <Empty message="No races scheduled for this season." />
  const nextRound = schedule.data.races.find(
    ({ status }) => status === 'upcoming' || status === 'in_progress',
  )?.round
  return (
    <Reveal delay={REVEAL_STAGGER_SECONDS}>
      <ol aria-label={`${season} race calendar`} className="border-t border-jet">
        {schedule.data.races.map((race) => (
          <ScheduleRow
            key={race.round}
            season={season}
            race={race}
            isNext={race.round === nextRound}
          />
        ))}
      </ol>
    </Reveal>
  )
}

export default function SchedulePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = useStatus()
  const urlSeason = parsePositiveIntParam(searchParams.get(SEASON_PARAM)) ?? undefined
  const season = urlSeason ?? status.data?.season ?? undefined
  const waitingForStatus = urlSeason === undefined && status.isPending

  let body = <Empty message="No schedule data yet." />
  if (waitingForStatus) body = <Loading />
  else if (urlSeason === undefined && status.isError) body = <ErrorMessage />
  else if (season !== undefined) body = <SeasonSchedule season={season} />

  return (
    <div className="flex flex-col gap-10 md:gap-12">
      <Reveal>
        <header className="flex flex-wrap items-end justify-between gap-4 border-b-[3px] border-double border-jet pb-6">
          <div>
            {season !== undefined && <Kicker>Season {season}</Kicker>}
            <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
              {PAGE_TITLE}
            </h1>
          </div>
          <SeasonSelect
            value={season}
            onChange={(year) => setSearchParams({ [SEASON_PARAM]: String(year) })}
          />
        </header>
      </Reveal>
      {body}
    </div>
  )
}
