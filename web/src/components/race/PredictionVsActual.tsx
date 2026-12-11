import { useRacePrediction } from '../../api/queries'
import type { RacePredictionEntry } from '../../api/types'
import { formatPosition } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'
import Kicker from '../editorial/Kicker'
import SectionTitle from '../editorial/SectionTitle'

const BASIS_LABELS = {
  qualifying: 'Based on qualifying results',
  form: 'Based on recent form',
  model_pre_qualifying: 'Based on the model, before qualifying',
  model_post_qualifying: 'Based on the model, with qualifying results',
}
const NO_VALUE = '-'
const EXACT_LABEL = 'Exact'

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
    <section>
      <SectionTitle>{completed ? 'Prediction vs actual' : 'Prediction'}</SectionTitle>
      {data.basis && <Kicker>{BASIS_LABELS[data.basis]}</Kicker>}
      {average !== null && (
        <p className="my-2 font-display text-[22px] font-bold">
          Average error: {average.toFixed(1)} positions
        </p>
      )}
      <table aria-label="Prediction" className="w-full table-fixed border-collapse text-left tabular-nums">
        <thead>
          <tr className="border-b border-jet text-[11px] uppercase tracking-[0.2em]">
            <th scope="col" className="py-2 pr-3 font-semibold">Predicted</th>
            {completed && (
              <th scope="col" className="border-l border-jet/25 py-2 pl-3 font-semibold">Actual</th>
            )}
          </tr>
        </thead>
        <tbody>
          {data.entries.map((entry) => {
            const isExact = completed && difference(entry) === 0
            return (
              <tr
                key={entry.driver.id}
                className={`border-b border-dotted border-jet/40 ${isExact ? 'text-pennred' : ''}`}
              >
                <td className="py-2 pr-3">
                  <span className="flex items-center gap-2">
                    <span className="font-display text-xl font-black">
                      P{entry.predicted_position}
                    </span>
                    <DriverAvatar driver={entry.driver} size={28} />
                    <span>
                      {entry.driver.given_name} {entry.driver.family_name}
                    </span>
                  </span>
                </td>
                {completed && (
                  <td className="border-l border-jet/25 py-2 pl-3">
                    {entry.actual_position === null ? (
                      NO_VALUE
                    ) : (
                      <span className="flex flex-wrap items-baseline gap-x-3">
                        <span className="font-display text-xl font-black">
                          {formatPosition(entry.actual_position, null)}
                        </span>
                        <span>{isExact ? EXACT_LABEL : formatDifference(difference(entry))}</span>
                      </span>
                    )}
                  </td>
                )}
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
