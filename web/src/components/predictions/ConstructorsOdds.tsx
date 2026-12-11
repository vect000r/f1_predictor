import type { ConstructorOutlook } from '../../api/types'
import { formatPointsRange } from '../../lib/predictionViz'
import SectionTitle from '../editorial/SectionTitle'
import ProbabilityBar from './ProbabilityBar'
import TeamMark from './TeamMark'

interface ConstructorsOddsProps {
  constructors: ConstructorOutlook[]
  isFinal: boolean
}

export default function ConstructorsOdds({ constructors, isFinal }: ConstructorsOddsProps) {
  if (constructors.length === 0) return null
  const ordered = [...constructors].sort(
    (a, b) => b.p_title - a.p_title || b.expected_points - a.expected_points,
  )
  return (
    <section aria-label="Constructors' title" className="space-y-3">
      <SectionTitle>Constructors' title</SectionTitle>
      <ol className="border-t border-jet">
        {ordered.map((outlook) => (
          <li
            key={outlook.constructor.id}
            className="space-y-1 border-b border-dotted border-jet/40 py-3"
          >
            <div className="flex items-baseline justify-between gap-3">
              <p className="flex items-center gap-2 font-display font-bold">
                <TeamMark constructorId={outlook.constructor.id} />
                {outlook.constructor.name}
              </p>
              <p className="text-sm tabular-nums">
                {isFinal
                  ? `${Math.round(outlook.current_points)} points`
                  : `8 in 10 simulations end on ${formatPointsRange(outlook.points_p10, outlook.points_p90)} points`}
              </p>
            </div>
            <ProbabilityBar probability={outlook.p_title} accent />
          </li>
        ))}
      </ol>
    </section>
  )
}
