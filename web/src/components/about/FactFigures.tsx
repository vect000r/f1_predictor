import type { ReactNode } from 'react'
import { useSchedule, useSeasons, useStatus } from '../../api/queries'
import { formatDateTime } from '../../lib/format'
import { scheduledRaces } from '../../lib/headlines'
import Stat from '../motion/Stat'

interface Figure {
  label: string
  value: ReactNode
}

function useFigures(): Figure[] {
  const status = useStatus()
  const seasons = useSeasons()
  const schedule = useSchedule(status.data?.season ?? undefined)
  const seasonCount = seasons.data?.seasons.length ?? 0
  const roundCount = scheduledRaces(schedule.data).length
  const completed = status.data?.latest_completed_round ?? null
  const syncedAt = status.data?.last_sync_at ?? null

  const figures: Figure[] = []
  if (seasonCount > 0) {
    figures.push({ label: 'Seasons covered', value: <Stat value={seasonCount} /> })
  }
  if (roundCount > 0) {
    figures.push({ label: 'Rounds this season', value: <Stat value={roundCount} /> })
  }
  if (completed !== null) {
    figures.push({ label: 'Latest completed round', value: <Stat value={completed} /> })
  }
  if (syncedAt !== null) {
    figures.push({
      label: 'Last data sync',
      value: (
        <time dateTime={syncedAt} className="block text-[22px] leading-tight">
          {formatDateTime(syncedAt)}
        </time>
      ),
    })
  }
  return figures
}

export default function FactFigures() {
  const figures = useFigures()
  if (figures.length === 0) return null
  return (
    <dl
      aria-label="The data in figures"
      className="grid grid-cols-2 items-end gap-x-8 gap-y-5 border-b border-jet pb-5 md:grid-cols-4"
    >
      {figures.map(({ label, value }) => (
        <div key={label}>
          <dt className="text-[11px] font-semibold uppercase tracking-[0.2em]">{label}</dt>
          <dd className="font-display text-[64px] font-black leading-none text-pennred">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
