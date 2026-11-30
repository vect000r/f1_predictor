import { useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useDrivers, useStatus } from '../api/queries'
import SeasonSelect from '../components/SeasonSelect'
import DriverCard from '../components/drivers/DriverCard'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'

const SEASON_PARAM = 'season'
const NOT_FOUND_STATUS = 404
const DIGITS = /^\d+$/

function parseSeason(value: string | null): number | undefined {
  if (value === null || !DIGITS.test(value)) return undefined
  const year = Number(value)
  return year > 0 ? year : undefined
}

interface SeasonDriversProps {
  season: number
}

function SeasonDrivers({ season }: SeasonDriversProps) {
  const drivers = useDrivers(season)
  if (drivers.isPending) return <Loading />
  if (drivers.isError) {
    const notFound = drivers.error instanceof ApiError && drivers.error.status === NOT_FOUND_STATUS
    return <ErrorMessage message={notFound ? 'Season not found.' : undefined} />
  }
  if (drivers.data.drivers.length === 0) return <Empty message="No drivers in this season yet." />
  return (
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {drivers.data.drivers.map((entry) => (
        <li key={entry.driver.id}>
          <DriverCard entry={entry} season={season} />
        </li>
      ))}
    </ul>
  )
}

export default function DriversPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = useStatus()
  const urlSeason = parseSeason(searchParams.get(SEASON_PARAM))
  const season = urlSeason ?? status.data?.standings_season ?? status.data?.season ?? undefined

  let body = <Empty message="No driver data yet." />
  if (urlSeason === undefined && status.isPending) body = <Loading />
  else if (urlSeason === undefined && status.isError) body = <ErrorMessage />
  else if (season !== undefined) body = <SeasonDrivers season={season} />

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-bold">Drivers</h1>
      <SeasonSelect
        value={season}
        onChange={(year) => setSearchParams({ [SEASON_PARAM]: String(year) })}
      />
      {body}
    </div>
  )
}
