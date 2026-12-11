import { Link } from 'react-router'
import { useRacePrediction } from '../../api/queries'
import SectionTitle from '../editorial/SectionTitle'
import { RaceAccuracyQuote } from '../predictions/AccuracyQuote'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

export default function PredictionPreview() {
  const { data, isError, isPending } = useRacePrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />
  if (data.backtest === null) return null
  return (
    <section aria-label="How we did" className="space-y-3">
      <SectionTitle>How we did</SectionTitle>
      <RaceAccuracyQuote backtest={data.backtest} />
      <Link to="/predictions" className="inline-block text-[13px] underline hover:text-pennred">
        All predictions
      </Link>
    </section>
  )
}
