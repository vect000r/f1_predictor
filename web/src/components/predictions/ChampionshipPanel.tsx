import { useChampionshipPrediction } from '../../api/queries'
import type { ChampionshipPredictionResponse } from '../../api/types'
import DriverAvatar from '../DriverAvatar'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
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
    <table className="w-full text-left">
      <thead>
        <tr className="border-b border-jet/20">
          <th scope="col" className="p-2">
            {isFinal ? 'Position' : 'Projected'}
          </th>
          <th scope="col" className="p-2">
            Driver
          </th>
          {isFinal ? (
            <th scope="col" className="p-2">
              Points
            </th>
          ) : (
            <>
              <th scope="col" className="p-2">
                Current points
              </th>
              <th scope="col" className="p-2">
                Projected points
              </th>
              <th scope="col" className="p-2">
                Points per race
              </th>
            </>
          )}
        </tr>
      </thead>
      <tbody>
        {prediction.entries.map((entry) => (
          <tr key={entry.driver.id} className="border-b border-jet/10">
            <td className="p-2">{entry.projected_position}</td>
            <td className="p-2">
              <span className="flex items-center gap-2">
                <DriverAvatar driver={entry.driver} constructor={null} size={28} />
                {entry.driver.given_name} {entry.driver.family_name}
              </span>
            </td>
            {isFinal ? (
              <td className="p-2">{points(entry.projected_points)}</td>
            ) : (
              <>
                <td className="p-2">{points(entry.current_points)}</td>
                <td className="p-2">{points(entry.projected_points)}</td>
                <td className="p-2">{points(entry.points_per_race)}</td>
              </>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function ChampionshipPanel() {
  const { data, isError, isPending } = useChampionshipPrediction()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />

  return (
    <section aria-label="Championship prediction" className="space-y-3">
      <h2 className="text-xl font-bold">Championship</h2>
      {data.state === 'unavailable' ? (
        <p>{data.unavailable_reason ? UNAVAILABLE_TEXT[data.unavailable_reason] : null}</p>
      ) : (
        <>
          <p className="font-bold">
            {data.state === 'final' ? FINAL_LABEL : projectionLabel(data)}
          </p>
          <EntriesTable prediction={data} />
        </>
      )}
      <BacktestSummary kind="championship" backtest={data.backtest} />
    </section>
  )
}
