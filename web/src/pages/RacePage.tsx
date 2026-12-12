import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client'
import { useRace } from '../api/queries'
import type { CircuitRef } from '../api/types'
import RaceStatusBadge from '../components/RaceStatusBadge'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import SectionTitle from '../components/editorial/SectionTitle'
import Reveal from '../components/motion/Reveal'
import PaceSection from '../components/race/PaceSection'
import PredictionVsActual from '../components/race/PredictionVsActual'
import QualifyingTable from '../components/race/QualifyingTable'
import ResultTable from '../components/race/ResultTable'
import SessionList from '../components/race/SessionList'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { formatDate } from '../lib/format'
import { parsePositiveIntParam } from '../lib/params'

const NOT_FOUND_STATUS = 404
const NO_RESULTS_MESSAGE = 'No results yet'

function describeCircuit({ name, locality, country }: CircuitRef): string {
  return [name, locality, country].filter(Boolean).join(', ')
}

function RaceNotFound() {
  return (
    <div className="space-y-3 border-b-[3px] border-double border-jet pb-6">
      <Kicker>Error 404</Kicker>
      <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em]">Race not found</h1>
      <Link to="/schedule" className="font-semibold underline hover:text-pennred">
        Back to the schedule
      </Link>
    </div>
  )
}

interface ResultSectionProps {
  title: string
  isEmpty: boolean
  delay: number
  children: ReactNode
}

function ResultSection({ title, isEmpty, delay, children }: ResultSectionProps) {
  return (
    <Reveal delay={delay}>
      <section>
        <SectionTitle>{title}</SectionTitle>
        {isEmpty ? <Empty message={NO_RESULTS_MESSAGE} /> : children}
      </section>
    </Reveal>
  )
}

export default function RacePage() {
  const params = useParams()
  const season = parsePositiveIntParam(params.season) ?? undefined
  const round = parsePositiveIntParam(params.round) ?? undefined
  const { data: race, error, isPending } = useRace(season, round)

  if (season === undefined || round === undefined) return <RaceNotFound />
  if (error instanceof ApiError && error.status === NOT_FOUND_STATUS) return <RaceNotFound />
  if (error) return <ErrorMessage />
  if (isPending) return <Loading />

  return (
    <div className="space-y-10 md:space-y-12">
      <Reveal>
        <header className="space-y-3 border-b-[3px] border-double border-jet pb-6">
          <Kicker>
            Round {race.round} · {formatDate(race.date)}
          </Kicker>
          <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
            {race.name}
          </h1>
          <Lede>{describeCircuit(race.circuit)}</Lede>
          <RaceStatusBadge status={race.status} />
        </header>
      </Reveal>
      <ResultSection title="Race" isEmpty={race.results.race.length === 0} delay={0.2}>
        <ResultTable label="Race" rows={race.results.race} />
      </ResultSection>
      {race.has_sprint && (
        <ResultSection title="Sprint" isEmpty={race.results.sprint.length === 0} delay={0.4}>
          <ResultTable label="Sprint" rows={race.results.sprint} />
        </ResultSection>
      )}
      <ResultSection title="Qualifying" isEmpty={race.results.qualifying.length === 0} delay={0.6}>
        <QualifyingTable rows={race.results.qualifying} />
      </ResultSection>
      <Reveal delay={0.8} className="empty:hidden">
        <PaceSection season={season} round={round} />
      </Reveal>
      <Reveal delay={1} className="empty:hidden">
        <PredictionVsActual season={season} round={round} />
      </Reveal>
      <Reveal delay={1.2}>
        <section>
          <SectionTitle>Sessions</SectionTitle>
          <SessionList sessions={race.sessions} />
        </section>
      </Reveal>
    </div>
  )
}
