import { Link } from 'react-router'
import { useRacePrediction } from '../../api/queries'
import type { RacePredictionResponse } from '../../api/types'
import DriverAvatar from '../DriverAvatar'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import BacktestSummary from './BacktestSummary'

const NO_VALUE = '-'
const STATE_LABELS = {
  upcoming: 'Upcoming',
  completed: 'Completed: prediction vs result',
} as const
const BASIS_TEXT = {
  qualifying: 'Based on the qualifying order',
  form: 'Based on recent form (average finishing position over recent races)',
} as const
const UNAVAILABLE_TEXT = {
  no_races: 'No race data yet.',
  insufficient_data: 'Not enough data to predict this race yet.',
} as const

function Title({ prediction }: { prediction: RacePredictionResponse }) {
  const { season, round, race_name } = prediction
  if (season === null || round === null || race_name === null) return null
  return (
    <h2 className="text-xl font-bold">
      <Link to={`/races/${season}/${round}`} className="underline hover:text-pennred">
        {race_name} · round {round}
      </Link>
    </h2>
  )
}

function EntriesTable({ prediction }: { prediction: RacePredictionResponse }) {
  const showActual = prediction.state === 'completed'
  return (
    <table className="w-full text-left">
      <thead>
        <tr className="border-b border-jet/20">
          <th scope="col" className="p-2">Predicted</th>
          <th scope="col" className="p-2">Driver</th>
          <th scope="col" className="p-2">Constructor</th>
          {showActual && <th scope="col" className="p-2">Actual</th>}
        </tr>
      </thead>
      <tbody>
        {prediction.entries.map(({ predicted_position, driver, constructor, actual_position }) => (
          <tr key={driver.id} className="border-b border-jet/10">
            <td className="p-2">{predicted_position}</td>
            <td className="p-2">
              <span className="flex items-center gap-2">
                <DriverAvatar driver={driver} constructor={constructor} size={28} />
                {driver.given_name} {driver.family_name}
              </span>
            </td>
            <td className="p-2">{constructor?.name ?? NO_VALUE}</td>
            {showActual && <td className="p-2">{actual_position ?? NO_VALUE}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function RacePredictionPanel() {
  const { data, isError, isPending } = useRacePrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />

  return (
    <section aria-label="Race prediction" className="space-y-3">
      <Title prediction={data} />
      {data.state === 'unavailable' ? (
        <p>{data.unavailable_reason ? UNAVAILABLE_TEXT[data.unavailable_reason] : null}</p>
      ) : (
        <>
          <p className="font-bold">{STATE_LABELS[data.state]}</p>
          {data.basis && <p>{BASIS_TEXT[data.basis]}</p>}
          <EntriesTable prediction={data} />
        </>
      )}
      <BacktestSummary kind="race" backtest={data.backtest} />
    </section>
  )
}
