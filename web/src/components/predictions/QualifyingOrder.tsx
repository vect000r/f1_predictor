import { useQualifyingPrediction } from '../../api/queries'
import { formatProbability } from '../../lib/predictionViz'
import SectionTitle from '../editorial/SectionTitle'

const TOP_COUNT = 10

export default function QualifyingOrder() {
  const { data } = useQualifyingPrediction()
  if (!data || data.state === 'unavailable') return null
  const entries = [...data.entries].sort((a, b) => a.predicted_position - b.predicted_position)
  return (
    <section aria-label="Qualifying prediction" className="space-y-3">
      <SectionTitle>Qualifying order</SectionTitle>
      <ol className="border-t border-jet tabular-nums">
        {entries.slice(0, TOP_COUNT).map((entry) => (
          <li
            key={entry.driver.id}
            className="flex flex-wrap items-baseline gap-x-3 border-b border-dotted border-jet/40 py-1"
          >
            <span className="w-8 shrink-0 font-display text-lg font-black">
              {entry.predicted_position}
            </span>
            <span className="min-w-0 flex-1">
              {entry.driver.family_name}
              {entry.low_data && <span className="ml-2 text-xs italic">low data</span>}
            </span>
            <span className="text-sm">Pole {formatProbability(entry.p_pole)}</span>
            <span className="text-sm">Top 10 {formatProbability(entry.p_top10)}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}
