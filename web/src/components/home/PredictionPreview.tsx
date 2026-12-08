import { Link } from 'react-router'
import { useRacePrediction } from '../../api/queries'
import type { RacePredictionResponse } from '../../api/types'
import DriverAvatar from '../DriverAvatar'
import Empty from '../states/Empty'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const PREVIEW_ROWS = 3
const BASIS_LABELS = { qualifying: 'from qualifying', form: 'from recent form' }
const UNAVAILABLE_TEXT = {
  no_races: 'No races to predict yet.',
  insufficient_data: 'Not enough data to predict this race yet.',
}

function describeUnavailable({ unavailable_reason }: RacePredictionResponse): string {
  return unavailable_reason === null
    ? UNAVAILABLE_TEXT.insufficient_data
    : UNAVAILABLE_TEXT[unavailable_reason]
}

export default function PredictionPreview() {
  const { data, isError, isPending } = useRacePrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />
  return (
    <section aria-labelledby="prediction-preview-heading" className="space-y-2">
      <h2 id="prediction-preview-heading" className="text-xl font-bold">
        Race prediction{data.race_name === null ? '' : ` · ${data.race_name}`}
      </h2>
      {data.state === 'unavailable' ? (
        <Empty message={describeUnavailable(data)} />
      ) : (
        <>
          {data.basis !== null && <p>{BASIS_LABELS[data.basis]}</p>}
          <ol className="space-y-1">
            {data.entries.slice(0, PREVIEW_ROWS).map(({ predicted_position, driver, constructor }) => (
              <li key={driver.id} className="flex items-center gap-2">
                <span className="w-6 font-bold">{predicted_position}</span>
                <DriverAvatar driver={driver} constructor={constructor} size={28} />
                <span>
                  {driver.given_name} {driver.family_name}
                </span>
              </li>
            ))}
          </ol>
        </>
      )}
      <Link to="/predictions" className="underline hover:text-pennred">
        All predictions
      </Link>
    </section>
  )
}
