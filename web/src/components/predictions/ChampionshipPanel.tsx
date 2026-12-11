import { useChampionshipPrediction } from '../../api/queries'
import type { ChampionshipPredictionResponse } from '../../api/types'
import EditorialTable from '../editorial/EditorialTable'
import Lede from '../editorial/Lede'
import SectionTitle from '../editorial/SectionTitle'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import { ChampionshipAccuracyQuote } from './AccuracyQuote'
import BacktestSummary from './BacktestSummary'

const POINTS_DECIMALS = 1
const FINAL_LABEL = 'Final standings: the season is complete'
const UNAVAILABLE_TEXT = {
  no_completed_rounds: 'No races are complete yet, so there is nothing to project.',
  no_data: 'No championship data yet.',
} as const

function points(value: number): string {
  return value.toFixed(POINTS_DECIMALS)
}

function projectionLabel(prediction: ChampionshipPredictionResponse): string {
  const { after_round, remaining_races, remaining_sprints } = prediction
  return (
    `Projection after round ${after_round}, with ${remaining_races} races ` +
    `and ${remaining_sprints} sprints left`
  )
}

function EntriesTable({ prediction }: { prediction: ChampionshipPredictionResponse }) {
  const isFinal = prediction.state === 'final'
  return (
    <EditorialTable label="Championship order">
      <thead>
        <tr>
          <th scope="col">{isFinal ? 'Position' : 'Projected'}</th>
          <th scope="col">Driver</th>
          {isFinal ? (
            <th scope="col">Points</th>
          ) : (
            <>
              <th scope="col">Current points</th>
              <th scope="col">Projected points</th>
              <th scope="col">Points per race</th>
            </>
          )}
        </tr>
      </thead>
      <tbody>
        {prediction.entries.map((entry) => (
          <tr key={entry.driver.id}>
            <td className="font-display text-xl font-black">{entry.projected_position}</td>
            <td>
              {entry.driver.given_name} {entry.driver.family_name}
            </td>
            {isFinal ? (
              <td>{points(entry.projected_points)}</td>
            ) : (
              <>
                <td>{points(entry.current_points)}</td>
                <td className="font-semibold">{points(entry.projected_points)}</td>
                <td>{points(entry.points_per_race)}</td>
              </>
            )}
          </tr>
        ))}
      </tbody>
    </EditorialTable>
  )
}

export default function ChampionshipPanel() {
  const { data, isError, isPending } = useChampionshipPrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />

  return (
    <section aria-label="Championship prediction" className="space-y-3">
      <SectionTitle>Championship</SectionTitle>
      {data.state === 'unavailable' ? (
        <Lede>
          <i>{data.unavailable_reason ? UNAVAILABLE_TEXT[data.unavailable_reason] : null}</i>
        </Lede>
      ) : (
        <>
          <p className="font-semibold">
            {data.state === 'final' ? FINAL_LABEL : projectionLabel(data)}
          </p>
          <EntriesTable prediction={data} />
        </>
      )}
      {data.backtest && <ChampionshipAccuracyQuote backtest={data.backtest} />}
      <BacktestSummary kind="championship" backtest={data.backtest} />
    </section>
  )
}
