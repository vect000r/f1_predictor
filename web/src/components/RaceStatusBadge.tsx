import type { RaceStatus } from '../api/types'

const BADGES: Record<RaceStatus, { label: string; className: string }> = {
  upcoming: { label: 'Upcoming', className: 'border-jet text-jet' },
  in_progress: { label: 'In progress', className: 'border-jet bg-jet text-paper' },
  completed: { label: 'Completed', className: 'border-silver bg-silver text-jet' },
  cancelled: { label: 'Cancelled', className: 'border-jet text-jet line-through' },
}

interface RaceStatusBadgeProps {
  status: RaceStatus
}

export default function RaceStatusBadge({ status }: RaceStatusBadgeProps) {
  const { label, className } = BADGES[status]
  return <span className={`inline-block border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-[0.2em] ${className}`}>{label}</span>
}
