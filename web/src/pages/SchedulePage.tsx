import { Link, useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useSchedule, useStatus } from '../api/queries'
import type { RaceSummary } from '../api/types'
import RaceStatusBadge from '../components/RaceStatusBadge'
import SeasonSelect from '../components/SeasonSelect'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { formatDate, formatDateTime } from '../lib/format'

const SEASON_PARAM = 'season'
const NOT_FOUND_STATUS = 404
const DIGITS = /^\d+$/
const LINK_CLASS = 'underline hover:text-pennred'
const HEADER_CELL_CLASS = 'p-2 font-bold'
const CELL_CLASS = 'p-2 align-top'

function parseSeason(value: string | null): number | undefined {
  if (value === null || !DIGITS.test(value)) return undefined
  const year = Number(value)
  return year > 0 ? year : undefined
}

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
}

function ScheduleRow({ season, race }: ScheduleRowProps) {
  const nameClass = race.status === 'cancelled' ? 'line-through' : ''
  return (
    <tr className="border-b border-jet/20">
      <td className={CELL_CLASS}>{race.round}</td>
      <td className={CELL_CLASS}>
        <Link to={`/races/${season}/${race.round}`} className={`${LINK_CLASS} ${nameClass}`}>
          {race.name}
        </Link>
        {race.has_sprint && (
          <span className="ml-2 border border-caramel px-1 text-xs font-bold text-jet">Sprint</span>
        )}
      </td>
      <td className={CELL_CLASS}>{circuitLabel(race)}</td>
      <td className={CELL_CLASS}>{raceDateLabel(race)}</td>
      <td className={CELL_CLASS}>
        <RaceStatusBadge status={race.status} />
      </td>
    </tr>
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
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left">
        <caption className="sr-only">{season} race calendar</caption>
        <thead>
          <tr className="border-b border-jet">
            <th scope="col" className={HEADER_CELL_CLASS}>
              Round
            </th>
            <th scope="col" className={HEADER_CELL_CLASS}>
              Race
            </th>
            <th scope="col" className={HEADER_CELL_CLASS}>
              Circuit
            </th>
            <th scope="col" className={HEADER_CELL_CLASS}>
              Date
            </th>
            <th scope="col" className={HEADER_CELL_CLASS}>
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {schedule.data.races.map((race) => (
            <ScheduleRow key={race.round} season={season} race={race} />
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function SchedulePage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = useStatus()
  const urlSeason = parseSeason(searchParams.get(SEASON_PARAM))
  const season = urlSeason ?? status.data?.season ?? undefined
  const waitingForStatus = urlSeason === undefined && status.isPending

  let body = <Empty message="No schedule data yet." />
  if (waitingForStatus) body = <Loading />
  else if (urlSeason === undefined && status.isError) body = <ErrorMessage />
  else if (season !== undefined) body = <SeasonSchedule season={season} />

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">Schedule</h1>
      <SeasonSelect
        value={season}
        onChange={(year) => setSearchParams({ [SEASON_PARAM]: String(year) })}
      />
      {body}
    </div>
  )
}
