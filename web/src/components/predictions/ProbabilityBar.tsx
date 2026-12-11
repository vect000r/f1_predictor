import { formatProbability } from '../../lib/predictionViz'

interface ProbabilityBarProps {
  probability: number
  accent?: boolean
}

export default function ProbabilityBar({ probability, accent = false }: ProbabilityBarProps) {
  return (
    <span className="flex min-w-14 flex-col gap-1">
      <span className={`font-semibold tabular-nums ${accent ? 'text-pennred' : ''}`}>
        {formatProbability(probability)}
      </span>
      <span aria-hidden="true" className="block h-2 w-full bg-silver">
        <span
          data-bar="probability"
          className={`block h-full ${accent ? 'bg-pennred' : 'bg-jet'}`}
          style={{ width: `${probability * 100}%` }}
        />
      </span>
    </span>
  )
}
