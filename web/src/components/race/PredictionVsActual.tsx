import { useRacePrediction } from '../../api/queries'
import type { RacePredictionEntry } from '../../api/types'
import { formatPosition } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'

const BASIS_LABELS = {
  qualifying: 'Based on qualifying results',
  form: 'Based on recent form',
}
const NO_VALUE = '-'

function difference(entry: RacePredictionEntry): number | null {
  return entry.actual_position === null ? null : entry.actual_position - entry.predicted_position
}

function formatDifference(value: number | null): string {
  if (value === null) return NO_VALUE
  return value > 0 ? `+${value}` : String(value)
}

function averageError(entries: RacePredictionEntry[]): number | null {
  const errors = entries.map(difference).filter((value) => value !== null)
  if (errors.length === 0) return null
  const total = errors.reduce((sum, value) => sum + Math.abs(value), 0)
  return total / errors.length
}

interface PredictionVsActualProps {
  season: number
  round: number
}

export default function PredictionVsActual({ season, round }: PredictionVsActualProps) {
  const { data } = useRacePrediction({ season, round })
  if (!data || data.state === 'unavailable') return null

  const completed = data.state === 'completed'
  const average = completed ? averageError(data.entries) : null
  return (
    <section className="space-y-2">
      <h2 className="text-xl font-bold">{completed ? 'Prediction vs actual' : 'Prediction'}</h2>
      {data.basis && <p className="text-sm text-jet/70">{BASIS_LABELS[data.basis]}</p>}
      {average !== null && (
        <p className="font-bold">Average error: {average.toFixed(1)} positions</p>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-left" aria-label="Prediction">
          <thead>
            <tr className="border-b border-jet/20">
              <th scope="col" className="p-2">
                Driver
              </th>
              <th scope="col" className="p-2 text-right">
                Predicted
              </th>
              {completed && (
                <th scope="col" className="p-2 text-right">
                  Actual
                </th>
              )}
              {completed && (
                <th scope="col" className="p-2 text-right">
                  Difference
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {data.entries.map((entry) => (
              <tr key={entry.driver.id} className="border-b border-jet/10">
                <td className="p-2">
                  <span className="flex items-center gap-2">
                    <DriverAvatar driver={entry.driver} constructor={entry.constructor} size={28} />
                    {entry.driver.given_name} {entry.driver.family_name}
                  </span>
                </td>
                <td className="p-2 text-right">P{entry.predicted_position}</td>
                {completed && (
                  <td className="p-2 text-right">
                    {entry.actual_position === null
                      ? NO_VALUE
                      : formatPosition(entry.actual_position, null)}
                  </td>
                )}
                {completed && (
                  <td className="p-2 text-right">{formatDifference(difference(entry))}</td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
