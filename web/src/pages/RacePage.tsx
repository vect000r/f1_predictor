import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client'
import { useRace } from '../api/queries'
import type { CircuitRef } from '../api/types'
import RaceStatusBadge from '../components/RaceStatusBadge'
import PredictionVsActual from '../components/race/PredictionVsActual'
import QualifyingTable from '../components/race/QualifyingTable'
import ResultTable from '../components/race/ResultTable'
import SessionList from '../components/race/SessionList'
import Empty from '../components/states/Empty'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'
import { parsePositiveIntParam } from '../lib/params'

const NOT_FOUND_STATUS = 404
const NO_RESULTS_MESSAGE = 'No results yet'

function describeCircuit({ name, locality, country }: CircuitRef): string {
  return [name, locality, country].filter(Boolean).join(', ')
}

function RaceNotFound() {
  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-bold">Race not found</h1>
      <Link to="/schedule" className="underline hover:text-pennred">
        Back to the schedule
      </Link>
    </div>
  )
}

interface ResultSectionProps {
  title: string
  isEmpty: boolean
  children: ReactNode
}

function ResultSection({ title, isEmpty, children }: ResultSectionProps) {
  return (
    <section className="space-y-2">
      <h2 className="text-xl font-bold">{title}</h2>
      {isEmpty ? <Empty message={NO_RESULTS_MESSAGE} /> : children}
    </section>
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
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold">{race.name}</h1>
        <p>Round {race.round}</p>
        <p>{describeCircuit(race.circuit)}</p>
        <RaceStatusBadge status={race.status} />
      </header>
      <ResultSection title="Race" isEmpty={race.results.race.length === 0}>
        <ResultTable label="Race" rows={race.results.race} />
      </ResultSection>
      {race.has_sprint && (
        <ResultSection title="Sprint" isEmpty={race.results.sprint.length === 0}>
          <ResultTable label="Sprint" rows={race.results.sprint} />
        </ResultSection>
      )}
      <ResultSection title="Qualifying" isEmpty={race.results.qualifying.length === 0}>
        <QualifyingTable rows={race.results.qualifying} />
      </ResultSection>
      <PredictionVsActual season={season} round={round} />
      <section className="space-y-2">
        <h2 className="text-xl font-bold">Sessions</h2>
        <SessionList sessions={race.sessions} />
      </section>
    </div>
  )
}
