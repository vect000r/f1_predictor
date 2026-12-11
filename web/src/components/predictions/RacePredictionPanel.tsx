import { Link } from 'react-router'
import { useRacePrediction } from '../../api/queries'
import type { RacePredictionResponse } from '../../api/types'
import SectionTitle from '../editorial/SectionTitle'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import GridComparison from './GridComparison'

function Title({ prediction }: { prediction: RacePredictionResponse }) {
  const { season, round, race_name } = prediction
  if (season === null || round === null || race_name === null) return null
  return (
    <SectionTitle>
      <Link to={`/races/${season}/${round}`} className="underline hover:text-pennred">
        {race_name} · round {round}
      </Link>
    </SectionTitle>
  )
}

export default function RacePredictionPanel() {
  const { data, isError, isPending } = useRacePrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />

  return (
    <section aria-label="Race prediction" className="space-y-3">
      <Title prediction={data} />
      {data.state !== 'unavailable' && (
        <GridComparison entries={data.entries} completed={data.state === 'completed'} />
      )}
    </section>
  )
}
