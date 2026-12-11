import { formatProbability } from '../../lib/predictionViz'

export default function ProbabilityBar({ probability }: { probability: number }) {
  return (
    <span className="flex flex-col gap-1 xl:flex-row xl:items-center xl:gap-2">
      <span className="w-10 shrink-0 tabular-nums xl:text-right">
        {formatProbability(probability)}
      </span>
      <span aria-hidden="true" className="h-2 w-10 shrink-0">
        <span
          data-bar="probability"
          className="block h-full bg-jet"
          style={{ width: `${probability * 100}%` }}
        />
      </span>
    </span>
  )
}
