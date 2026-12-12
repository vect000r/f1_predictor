import { useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useDrivers, useStatus } from '../api/queries'
import SeasonSelect from '../components/SeasonSelect'
import DriverCard from '../components/drivers/DriverCard'
import Kicker from '../components/editorial/Kicker'
import Reveal from '../components/motion/Reveal'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { parsePositiveIntParam } from '../lib/params'

const SEASON_PARAM = 'season'
const NOT_FOUND_STATUS = 404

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
    <Reveal delay={0.2}>
      <ul className="grid border-t border-jet md:grid-cols-2 md:gap-x-14">
        {drivers.data.drivers.map((entry) => (
          <li key={entry.driver.id} className="border-b border-dotted border-jet/40">
            <DriverCard entry={entry} season={season} />
          </li>
        ))}
      </ul>
    </Reveal>
  )
}

export default function DriversPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = useStatus()
  const urlSeason = parsePositiveIntParam(searchParams.get(SEASON_PARAM)) ?? undefined
  const season = urlSeason ?? status.data?.standings_season ?? status.data?.season ?? undefined

  let body = <Empty message="No driver data yet." />
  if (urlSeason === undefined && status.isPending) body = <Loading />
  else if (urlSeason === undefined && status.isError) body = <ErrorMessage />
  else if (season !== undefined) body = <SeasonDrivers season={season} />

  return (
    <div className="flex flex-col gap-10 md:gap-12">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b-[3px] border-double border-jet pb-6">
        <div>
          {season !== undefined && <Kicker>Season {season}</Kicker>}
          <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
            Drivers
          </h1>
        </div>
        <SeasonSelect
          value={season}
          onChange={(year) => setSearchParams({ [SEASON_PARAM]: String(year) })}
        />
      </header>
      {body}
    </div>
  )
}
