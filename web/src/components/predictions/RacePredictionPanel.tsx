import { Link } from 'react-router'
import { useRacePrediction } from '../../api/queries'
import type { RacePredictionResponse } from '../../api/types'
import EditorialTable from '../editorial/EditorialTable'
import Lede from '../editorial/Lede'
import SectionTitle from '../editorial/SectionTitle'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import { RaceAccuracyQuote } from './AccuracyQuote'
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
    <SectionTitle>
      <Link to={`/races/${season}/${round}`} className="underline hover:text-pennred">
        {race_name} · round {round}
      </Link>
    </SectionTitle>
  )
}

function actualClassName(predicted: number, actual: number | null): string | undefined {
  return predicted === actual ? 'font-semibold text-pennred' : undefined
}

function EntriesTable({ prediction }: { prediction: RacePredictionResponse }) {
  const showActual = prediction.state === 'completed'
  return (
    <EditorialTable label="Predicted race order">
      <thead>
        <tr>
          <th scope="col">Predicted</th>
          <th scope="col">Driver</th>
          <th scope="col">Team</th>
          {showActual && <th scope="col">Actual</th>}
        </tr>
      </thead>
      <tbody>
        {prediction.entries.map(({ predicted_position, driver, constructor, actual_position }) => (
          <tr key={driver.id}>
            <td className="font-display text-xl font-black">{predicted_position}</td>
            <td>
              {driver.given_name} {driver.family_name}
            </td>
            <td>{constructor?.name ?? NO_VALUE}</td>
            {showActual && (
              <td className={actualClassName(predicted_position, actual_position)}>
                {actual_position ?? NO_VALUE}
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </EditorialTable>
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
        <Lede>
          <i>{data.unavailable_reason ? UNAVAILABLE_TEXT[data.unavailable_reason] : null}</i>
        </Lede>
      ) : (
        <>
          <p className="font-semibold">{STATE_LABELS[data.state]}</p>
          {data.basis && <p>{BASIS_TEXT[data.basis]}</p>}
          <EntriesTable prediction={data} />
        </>
      )}
      {data.backtest && <RaceAccuracyQuote backtest={data.backtest} />}
      <BacktestSummary kind="race" backtest={data.backtest} />
    </section>
  )
}
