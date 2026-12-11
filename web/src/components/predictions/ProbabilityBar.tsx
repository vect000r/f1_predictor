import { formatProbability } from '../../lib/predictionViz'

export default function ProbabilityBar({ probability }: { probability: number }) {
  return (
    <span className="flex flex-col gap-1 md:flex-row md:items-center md:gap-2">
      <span className="w-10 shrink-0 tabular-nums md:text-right">
        {formatProbability(probability)}
      </span>
      <span aria-hidden="true" className="h-2 w-10 shrink-0 md:w-16">
        <span
          data-bar="probability"
          className="block h-full bg-jet"
          style={{ width: `${probability * 100}%` }}
        />
      </span>
    </span>
  )
}
