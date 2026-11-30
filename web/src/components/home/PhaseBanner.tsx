import { useStatus } from '../../api/queries'
import type { StatusResponse } from '../../api/types'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const NO_DATA_TEXT = 'No data yet. The first sync is still running.'

function describePhase({ phase, season, latest_completed_round }: StatusResponse): string {
  if (season === null) return NO_DATA_TEXT
  if (phase === 'off_season') return `The ${season} season is over. Final standings below.`
  if (phase === 'pre_season') return `The ${season} season starts soon.`
  if (latest_completed_round === null) return `${season} season`
  return `${season} season · after round ${latest_completed_round}`
}

export default function PhaseBanner() {
  const { data, isError, isPending } = useStatus()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />
  return <p className="bg-silver p-3 font-bold text-jet">{describePhase(data)}</p>
}
