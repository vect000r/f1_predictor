import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useConstructorStandings, useDriverStandings, useStatus } from '../api/queries'
import PointsChart from '../components/standings/PointsChart'
import ConstructorStandingsTable from '../components/standings/ConstructorStandingsTable'
import DriverStandingsTable from '../components/standings/DriverStandingsTable'
import SeasonSelect from '../components/SeasonSelect'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { parsePositiveIntParam } from '../lib/params'

const NOT_FOUND_STATUS = 404
const OFF_SEASON = 'off_season'
const EMPTY_TEXT = 'Standings appear after the first race.'
const VIEWS = [
  { value: 'drivers', label: 'Drivers' },
  { value: 'constructors', label: 'Constructors' },
] as const

function Frame({ children }: { children: ReactNode }) {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Standings</h1>
      {children}
    </div>
  )
}

export default function StandingsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = useStatus()
  const seasonParam = parsePositiveIntParam(searchParams.get('season')) ?? undefined
  const season = seasonParam ?? status.data?.standings_season ?? undefined
  const view = searchParams.get('view') === 'constructors' ? 'constructors' : 'drivers'
  const drivers = useDriverStandings(view === 'drivers' ? season : undefined)
  const constructors = useConstructorStandings(view === 'constructors' ? season : undefined)
  const active = view === 'drivers' ? drivers : constructors

  function updateParam(name: string, value: string) {
    const next = new URLSearchParams(searchParams)
    next.set(name, value)
    setSearchParams(next)
  }

  if (seasonParam === undefined && status.isPending) {
    return (
      <Frame>
        <Loading />
      </Frame>
    )
  }
  if (seasonParam === undefined && status.isError) {
    return (
      <Frame>
        <ErrorMessage />
      </Frame>
    )
  }
  if (season === undefined) {
    return (
      <Frame>
        <Empty message={EMPTY_TEXT} />
      </Frame>
    )
  }

  const isFinal = status.data?.phase === OFF_SEASON && status.data.standings_season === season
  const round = active.data?.round ?? null
  const notFound = active.error instanceof ApiError && active.error.status === NOT_FOUND_STATUS

  return (
    <Frame>
      <div className="flex flex-wrap items-center gap-4">
        <SeasonSelect value={season} onChange={(year) => updateParam('season', String(year))} />
        <div className="flex gap-2">
          {VIEWS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={view === value}
              onClick={() => updateParam('view', value)}
              className={`border border-jet px-3 py-1 ${view === value ? 'bg-jet text-white' : 'text-jet'}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {active.isPending && <Loading />}
      {active.error && <ErrorMessage message={notFound ? 'Season not found.' : undefined} />}
      {active.data && round === null && <Empty message={EMPTY_TEXT} />}
      {active.data && round !== null && (
        <>
          <p className="font-bold">{isFinal ? 'Final standings' : `After round ${round}`}</p>
          {view === 'drivers' && drivers.data && (
            <>
              <DriverStandingsTable standings={drivers.data.standings} />
              <PointsChart season={season} standings={drivers.data.standings} />
            </>
          )}
          {view === 'constructors' && constructors.data && (
            <ConstructorStandingsTable standings={constructors.data.standings} />
          )}
        </>
      )}
    </Frame>
  )
}
