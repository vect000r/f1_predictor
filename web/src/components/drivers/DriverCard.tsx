import { Link } from 'react-router'
import type { DriverListEntry } from '../../api/types'
import { formatPoints } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'

interface DriverCardProps {
  entry: DriverListEntry
  season: number
}

export default function DriverCard({ entry, season }: DriverCardProps) {
  const { driver, constructor, permanent_number: number, standing } = entry
  const details = [driver.code, number === null ? null : `#${number}`].filter(Boolean).join(' · ')
  return (
    <Link
      to={`/drivers/${driver.id}?season=${season}`}
      className="flex items-center gap-3 border border-jet/20 p-3 hover:border-pennred"
    >
      <DriverAvatar driver={driver} constructor={constructor} size={48} />
      <span className="flex flex-col">
        <span className="font-bold">
          {driver.given_name} {driver.family_name}
        </span>
        {details && <span className="text-sm text-jet/70">{details}</span>}
        {constructor && <span className="text-sm">{constructor.name}</span>}
        {standing && (
          <span className="text-sm font-bold text-pennred">
            {standing.position !== null && `P${standing.position} · `}
            {formatPoints(standing.points)} pts
          </span>
        )}
      </span>
    </Link>
  )
}
