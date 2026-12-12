import { useQualifyingPrediction } from '../../api/queries'
import { formatProbability } from '../../lib/predictionViz'
import SectionTitle from '../editorial/SectionTitle'
import ProbabilityBar from './ProbabilityBar'
import TeamMark from './TeamMark'

const TOP_COUNT = 10

export default function QualifyingOrder() {
  const { data } = useQualifyingPrediction()
  if (!data || data.state === 'unavailable') return null
  const entries = [...data.entries].sort((a, b) => a.predicted_position - b.predicted_position)
  return (
    <section aria-label="Qualifying prediction" className="space-y-3">
      <SectionTitle>Qualifying order</SectionTitle>
      <p>The chance of pole and of reaching the top ten.</p>
      <ol className="border-t border-jet tabular-nums md:columns-2 md:gap-x-10">
        {entries.slice(0, TOP_COUNT).map((entry) => (
          <li
            key={entry.driver.id}
            className="grid break-inside-avoid grid-cols-[1.75rem_minmax(0,1fr)_4.5rem_3rem] items-center gap-x-2.5 border-b border-dotted border-jet/40 py-2 sm:grid-cols-[2.5rem_minmax(0,1fr)_8rem_4rem] sm:gap-x-3"
          >
            <span className="font-display text-2xl font-black text-pennred">
              {entry.predicted_position}
            </span>
            <span className="min-w-0">
              <span className="block truncate font-display font-bold">
                {entry.driver.family_name}
              </span>
              <span className="flex items-center gap-1.5 text-[11px] uppercase">
                <TeamMark constructorId={entry.constructor.id} />
                <span className="truncate">{entry.constructor.name}</span>
                {entry.low_data && <span className="normal-case italic">low data</span>}
              </span>
            </span>
            <span>
              <span className="block text-[11px] font-semibold uppercase tracking-[0.2em]">
                Pole
              </span>
              <ProbabilityBar probability={entry.p_pole} accent />
            </span>
            <span className="text-right">
              <span className="block text-[11px] font-semibold uppercase tracking-[0.2em]">
                Top 10
              </span>
              <span className="font-semibold">{formatProbability(entry.p_top10)}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}
