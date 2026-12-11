import { Link } from 'react-router'
import type { DriverListEntry } from '../../api/types'
import { formatPoints } from '../../lib/format'
import { readableTeamColor, teamColor } from '../../lib/teamColors'

const NUMBER_SIZE_PX = 32

interface DriverCardProps {
  entry: DriverListEntry
  season: number
}

export default function DriverCard({ entry, season }: DriverCardProps) {
  const { driver, constructor, permanent_number: number, standing } = entry
  const color = teamColor(constructor?.id)
  return (
    <Link
      to={`/drivers/${driver.id}?season=${season}`}
      className="flex items-baseline gap-4 py-3 hover:text-pennred"
    >
      <span
        className="w-12 shrink-0 font-display text-[32px] font-black leading-none"
        style={{ color: readableTeamColor(color, NUMBER_SIZE_PX, true) }}
      >
        {number}
      </span>
      <span className="flex flex-col">
        <span className="font-display text-xl font-bold">
          {driver.given_name} {driver.family_name}
        </span>
        {constructor && (
          <span className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-jet">
            <span aria-hidden="true" className="size-[3px]" style={{ backgroundColor: color }} />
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
