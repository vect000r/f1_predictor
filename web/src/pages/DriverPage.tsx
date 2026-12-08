import type { ReactNode } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useDriver, useStatus } from '../api/queries'
import type { DriverDetail } from '../api/types'
import DriverAvatar from '../components/DriverAvatar'
import DriverResultsTable from '../components/drivers/DriverResultsTable'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { formatPoints } from '../lib/format'

const DRIVER_ID_PATTERN = /^[a-z0-9_]{1,64}$/
const POSITIVE_INTEGER = /^[1-9]\d*$/
const NOT_FOUND_STATUS = 404
const AVATAR_SIZE = 64

function parseSeason(value: string | null): number | undefined {
  if (value === null || !POSITIVE_INTEGER.test(value)) return undefined
  const season = Number(value)
  return Number.isSafeInteger(season) ? season : undefined
}

function describeStanding(standing: DriverDetail['standing']): string {
  if (standing === null) return 'No championship standing yet.'
  const position = standing.position === null ? '-' : `P${standing.position}`
  const wins = standing.wins === 1 ? '1 win' : `${standing.wins} wins`
  return `Championship: ${position}, ${formatPoints(standing.points)} points, ${wins}`
}

function describeDriver({ driver, permanent_number, nationality }: DriverDetail): string {
  const number = permanent_number === null ? null : `#${permanent_number}`
  return [driver.code, number, nationality].filter(Boolean).join(' · ')
}

function Frame({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">{title}</h1>
      {children}
    </div>
  )
}

function NotFound({ season }: { season: number }) {
  return (
    <Frame title={`Driver not found in ${season}`}>
      <Link to={`/drivers?season=${season}`} className="underline hover:text-pennred">
        Back to the drivers
      </Link>
    </Frame>
  )
}

export default function DriverPage() {
  const { driverId } = useParams()
  const [searchParams] = useSearchParams()
  const status = useStatus()
  const seasonParam = parseSeason(searchParams.get('season'))
  const season = seasonParam ?? status.data?.standings_season ?? status.data?.season ?? undefined
  const validId = driverId !== undefined && DRIVER_ID_PATTERN.test(driverId) ? driverId : undefined
  const { data, error, isPending } = useDriver(season, validId)

  if (seasonParam === undefined && status.isPending) {
    return (
      <Frame title="Driver">
        <Loading />
      </Frame>
    )
  }
  if (seasonParam === undefined && status.isError) {
    return (
      <Frame title="Driver">
        <ErrorMessage />
      </Frame>
    )
  }
  if (season === undefined) {
    return (
      <Frame title="Driver">
        <Empty message="No season data yet." />
      </Frame>
    )
  }
  if (validId === undefined) return <NotFound season={season} />
  if (error instanceof ApiError && error.status === NOT_FOUND_STATUS) {
    return <NotFound season={season} />
  }
  if (error) {
    return (
      <Frame title="Driver">
        <ErrorMessage />
      </Frame>
    )
  }
  if (isPending) {
    return (
      <Frame title="Driver">
        <Loading />
      </Frame>
    )
  }

  const { driver, constructors, standing, results } = data
  const currentConstructor = constructors.at(-1) ?? null
  return (
    <Frame title={`${driver.given_name} ${driver.family_name}`}>
      <div className="flex flex-wrap items-center gap-4">
        <DriverAvatar driver={driver} constructor={currentConstructor} size={AVATAR_SIZE} />
        <div className="space-y-1">
          <p>{describeDriver(data)}</p>
          <p>{constructors.map(({ name }) => name).join(' → ')}</p>
          <p className="font-bold">{describeStanding(standing)}</p>
        </div>
      </div>
      <DriverResultsTable results={results} season={season} />
    </Frame>
  )
}
