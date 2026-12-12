import type { ReactNode } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useDriver, useStatus } from '../api/queries'
import type { DriverDetail } from '../api/types'
import DriverResultsTable from '../components/drivers/DriverResultsTable'
import BigNumeral from '../components/editorial/BigNumeral'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import SectionTitle from '../components/editorial/SectionTitle'
import Reveal from '../components/motion/Reveal'
import Stat from '../components/motion/Stat'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { readableTeamColor, teamColor } from '../lib/teamColors'

const DRIVER_ID_PATTERN = /^[a-z0-9_]{1,64}$/
const POSITIVE_INTEGER = /^[1-9]\d*$/
const NOT_FOUND_STATUS = 404
const NUMERAL_SIZE_PX = 140

function parseSeason(value: string | null): number | undefined {
  if (value === null || !POSITIVE_INTEGER.test(value)) return undefined
  const season = Number(value)
  return Number.isSafeInteger(season) ? season : undefined
}

function describeDriver({ nationality, constructors }: DriverDetail): string {
  const teams = constructors.map(({ name }) => name).join(' → ')
  return [nationality, teams].filter(Boolean).join(' · ')
}

function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[11px] font-semibold uppercase tracking-[0.2em]">{label}</dt>
      <dd className="font-display text-[44px] font-black leading-none text-pennred">{children}</dd>
    </div>
  )
}

function Standing({ standing }: { standing: DriverDetail['standing'] }) {
  if (standing === null) return <Empty message="No championship standing yet." />
  const { position, points, wins } = standing
  return (
    <dl className="flex flex-wrap gap-x-14 gap-y-4 border-y border-jet py-4">
      <Figure label="Position">
        {position === null ? '-' : <Stat value={position} prefix="P" />}
      </Figure>
      <Figure label="Points">
        <Stat value={points} decimals={Number.isInteger(points) ? 0 : 1} />
      </Figure>
      <Figure label="Wins">
        <Stat value={wins} />
      </Figure>
    </dl>
  )
}

function Frame({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="space-y-6">
      <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
        {title}
      </h1>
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

  const { driver, standing, results, permanent_number: number } = data
  const description = describeDriver(data)
  const numberColor = readableTeamColor(teamColor(data.constructors.at(-1)?.id), NUMERAL_SIZE_PX)
  return (
    <div className="space-y-10 md:space-y-12">
      <Reveal>
        <header className="flex flex-wrap items-end justify-between gap-6 border-b-[3px] border-double border-jet pb-6">
          <div className="space-y-3">
            {driver.code && <Kicker>{driver.code}</Kicker>}
            <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
              {driver.given_name} {driver.family_name}
            </h1>
            {description && <Lede>{description}</Lede>}
          </div>
          {number !== null && <BigNumeral color={numberColor}>{number}</BigNumeral>}
        </header>
      </Reveal>
      <Reveal delay={0.2}>
        <Standing standing={standing} />
      </Reveal>
      <Reveal delay={0.4}>
        <SectionTitle>Results</SectionTitle>
        <DriverResultsTable results={results} season={season} />
      </Reveal>
    </div>
  )
}
