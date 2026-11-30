import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client'
import { useRace } from '../api/queries'
import type { CircuitRef } from '../api/types'
import RaceStatusBadge from '../components/RaceStatusBadge'
import SessionList from '../components/race/SessionList'
import ErrorMessage from '../components/states/ErrorMessage'
import Loading from '../components/states/Loading'

const POSITIVE_INTEGER = /^[1-9]\d*$/
const NOT_FOUND_STATUS = 404

function parsePositiveInteger(value: string | undefined): number | undefined {
  return value !== undefined && POSITIVE_INTEGER.test(value) ? Number(value) : undefined
}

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

export default function RacePage() {
  const params = useParams()
  const season = parsePositiveInteger(params.season)
  const round = parsePositiveInteger(params.round)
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
      <section className="space-y-2">
        <h2 className="text-xl font-bold">Sessions</h2>
        <SessionList sessions={race.sessions} />
      </section>
    </div>
  )
}
