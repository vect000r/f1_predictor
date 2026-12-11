import { rankTooltipValues, type TooltipValue } from '../../lib/chartData'
import { formatPoints } from '../../lib/format'

const DRIVER_LIMIT = 10

interface ChartTooltipProps {
  active?: boolean
  values: TooltipValue[]
  round: number
  raceName?: string
  names: Record<string, string>
  format?: (value: number) => string
}

export default function ChartTooltip({
  active,
  values,
  round,
  raceName,
  names,
  format = formatPoints,
}: ChartTooltipProps) {
  if (!active || values.length === 0) return null
  const { shown, hidden } = rankTooltipValues(values, DRIVER_LIMIT)
  return (
    <div role="status" className="border border-jet bg-paper px-3 py-2 text-xs tabular-nums">
      <p className="font-display text-sm font-bold">
        Round {round}
        {raceName && ` · ${raceName}`}
      </p>
      <ol
        className="grid auto-cols-[minmax(0,1fr)] grid-flow-col gap-x-5"
        style={{ gridTemplateRows: `repeat(${Math.ceil(shown.length / 2)}, auto)` }}
      >
        {shown.map(({ id, points }) => (
          <li key={id} className="flex min-w-0 justify-between gap-2">
            <span className="min-w-0 truncate">{names[id]}</span>
            <span className="font-semibold">{format(points)}</span>
          </li>
        ))}
      </ol>
      {hidden > 0 && <p>+{hidden} more</p>}
    </div>
  )
}
