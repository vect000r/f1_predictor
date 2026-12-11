import { Link } from 'react-router'
import type { DriverListEntry } from '../../api/types'
import { formatPoints } from '../../lib/format'

interface DriverCardProps {
  entry: DriverListEntry
  season: number
}

export default function DriverCard({ entry, season }: DriverCardProps) {
  const { driver, constructor, permanent_number: number, standing } = entry
  return (
    <Link
      to={`/drivers/${driver.id}?season=${season}`}
      className="flex items-baseline gap-4 py-3 hover:text-pennred"
    >
      <span className="w-12 shrink-0 font-display text-[32px] font-black leading-none text-pennred">
        {number}
      </span>
      <span className="flex flex-col">
        <span className="font-display text-xl font-bold">
          {driver.given_name} {driver.family_name}
        </span>
        {constructor && (
          <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-jet">
            {constructor.name}
          </span>
        )}
      </span>
      {standing && (
        <span className="ml-auto whitespace-nowrap font-semibold tabular-nums">
          {standing.position !== null && `P${standing.position} · `}
          {formatPoints(standing.points)} pts
        </span>
      )}
    </Link>
  )
}
