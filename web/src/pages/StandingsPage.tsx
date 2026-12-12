import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import { useConstructorStandings, useDriverStandings, useStatus } from '../api/queries'
import SeasonSelect from '../components/SeasonSelect'
import Kicker from '../components/editorial/Kicker'
import RuledColumns from '../components/editorial/RuledColumns'
import SectionTitle from '../components/editorial/SectionTitle'
import Reveal from '../components/motion/Reveal'
import ConstructorStandingsTable from '../components/standings/ConstructorStandingsTable'
import DriverStandingsTable from '../components/standings/DriverStandingsTable'
import PointsChart from '../components/standings/PointsChart'
import TitleOddsChart from '../components/standings/TitleOddsChart'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { parsePositiveIntParam } from '../lib/params'

const NOT_FOUND_STATUS = 404
const OFF_SEASON = 'off_season'
const EMPTY_TEXT = 'Standings appear after the first race.'

function Frame({ kicker, children }: { kicker?: string; children: ReactNode }) {
  return (
    <div className="space-y-10 md:space-y-12">
      <header className="border-b-[3px] border-double border-jet pb-6">
        {kicker && <Kicker>{kicker}</Kicker>}
        <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
          Standings
        </h1>
      </header>
      {children}
    </div>
  )
}

export default function StandingsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const status = useStatus()
  const seasonParam = parsePositiveIntParam(searchParams.get('season')) ?? undefined
  const season = seasonParam ?? status.data?.standings_season ?? undefined
  const drivers = useDriverStandings(season)
  const constructors = useConstructorStandings(season)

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
  const round = drivers.data?.round ?? null
  const error = drivers.error ?? constructors.error
  const notFound = error instanceof ApiError && error.status === NOT_FOUND_STATUS
  const roundLabel = isFinal ? 'Final standings' : `After round ${round}`

  function selectSeason(year: number) {
    const next = new URLSearchParams(searchParams)
    next.set('season', String(year))
    setSearchParams(next)
  }

  let body = <Loading />
  if (drivers.data && round === null) body = <Empty message={EMPTY_TEXT} />
  else if (error) body = <ErrorMessage message={notFound ? 'Season not found.' : undefined} />
  else if (drivers.data && constructors.data) {
    body = (
      <>
        <Reveal>
          <PointsChart season={season} />
        </Reveal>
        <Reveal delay={0.1} className="empty:hidden">
          <TitleOddsChart season={season} />
        </Reveal>
        <Reveal delay={0.2}>
          <RuledColumns>
            <section>
              <SectionTitle>Drivers</SectionTitle>
              <DriverStandingsTable standings={drivers.data.standings} />
            </section>
            <section>
              <SectionTitle>Constructors</SectionTitle>
              <ConstructorStandingsTable standings={constructors.data.standings} />
            </section>
          </RuledColumns>
        </Reveal>
      </>
    )
  }

  return (
    <Frame kicker={round === null ? undefined : roundLabel}>
      <SeasonSelect value={season} onChange={selectSeason} />
      {body}
    </Frame>
  )
}
