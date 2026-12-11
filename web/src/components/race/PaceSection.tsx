import { useState } from 'react'
import { ApiError } from '../../api/client'
import { useRacePace } from '../../api/queries'
import { latestSessionType, practiceSessions, sessionLabel } from '../../lib/paceData'
import SectionTitle from '../editorial/SectionTitle'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import DegradationChart from './DegradationChart'
import PaceChart from './PaceChart'
import SessionPicker from './SessionPicker'

const NOT_FOUND_STATUS = 404

interface PaceSectionProps {
  season: number
  round: number
}

export default function PaceSection({ season, round }: PaceSectionProps) {
  const { data, error, isPending } = useRacePace(season, round)
  const [picked, setPicked] = useState<string | null>(null)

  if (error instanceof ApiError && error.status === NOT_FOUND_STATUS) return null
  if (isPending) return <Loading />
  if (error) return <ErrorMessage />

  const sessions = practiceSessions(data.sessions)
  const current =
    sessions.find(({ type }) => type === picked) ??
    sessions.find(({ type }) => type === latestSessionType(sessions))
  if (!current) return null

  return (
    <section className="space-y-4">
      <SectionTitle>Pace</SectionTitle>
      <p>
        Long-run pace gap to the fastest driver in {sessionLabel(current.type)}, from the laps the
        teams ran on race fuel.
      </p>
      <SessionPicker
        types={sessions.map(({ type }) => type)}
        value={current.type}
        onChange={setPicked}
      />
      <PaceChart drivers={current.drivers} label={`${sessionLabel(current.type)} long-run pace`} />
      <DegradationChart key={current.type} drivers={current.drivers} />
    </section>
  )
}
