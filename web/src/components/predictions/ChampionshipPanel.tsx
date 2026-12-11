import { useChampionshipPrediction } from '../../api/queries'
import type { ChampionshipPredictionResponse } from '../../api/types'
import Kicker from '../editorial/Kicker'
import Lede from '../editorial/Lede'
import SectionTitle from '../editorial/SectionTitle'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import ProjectionBars from './ProjectionBars'

const FINAL_LABEL = 'Final standings: the season is complete'
const UNAVAILABLE_TEXT = {
  no_completed_rounds: 'No races are complete yet, so there is nothing to project.',
  no_data: 'No championship data yet.',
} as const

function plural(count: number, noun: string): string {
  return `${count} ${count === 1 ? noun : `${noun}s`}`
}

function projectionLabel(prediction: ChampionshipPredictionResponse): string {
  const { after_round, remaining_races, remaining_sprints } = prediction
  return (
    `After round ${after_round}, ${plural(remaining_races, 'race')} ` +
    `and ${plural(remaining_sprints, 'sprint')} left`
  )
}

export default function ChampionshipPanel() {
  const { data, isError, isPending } = useChampionshipPrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />

  const isFinal = data.state === 'final'
  return (
    <section aria-label="Championship prediction" className="space-y-3">
      {data.state !== 'unavailable' && (
        <Kicker>{isFinal ? FINAL_LABEL : projectionLabel(data)}</Kicker>
      )}
      <SectionTitle>Championship</SectionTitle>
      {data.state === 'unavailable' ? (
        <Lede>
          <i>{data.unavailable_reason ? UNAVAILABLE_TEXT[data.unavailable_reason] : null}</i>
        </Lede>
      ) : (
        <ProjectionBars entries={data.entries} isFinal={isFinal} />
      )}
    </section>
  )
}
