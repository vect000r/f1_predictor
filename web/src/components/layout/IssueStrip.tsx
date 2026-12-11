import { useSchedule, useStatus } from '../../api/queries'
import type { RaceSummary, StatusResponse } from '../../api/types'
import { formatDate } from '../../lib/format'

const TIME_START = 11
const TIME_END = 16

function describeProgress(status: StatusResponse, races: RaceSummary[]): string | null {
  const scheduled = races.filter((race) => race.status !== 'cancelled')
  if (status.latest_completed_round !== null) {
    return `Round ${status.latest_completed_round} of ${scheduled.length}`
  }
  return scheduled.length === 0 ? null : `Season opens ${formatDate(scheduled[0].date)}`
}

function formatSyncTime(iso: string): string {
  return `${new Date(iso).toISOString().slice(TIME_START, TIME_END)} UTC`
}

export default function IssueStrip() {
  const status = useStatus()
  const schedule = useSchedule(status.data?.season ?? undefined)
  const ready = status.data !== undefined && schedule.data !== undefined
  const progress = ready ? describeProgress(status.data, schedule.data.races) : null
  return (
    <div
      data-testid="issue-strip"
      className="flex min-h-9 flex-wrap items-center justify-between gap-x-6 border-b border-jet py-2 text-[11px] uppercase tracking-[0.2em]"
    >
      {ready && (
        <>
          <span>Season {status.data.season}</span>
          {progress && <span>{progress}</span>}
          {status.data.last_sync_at && (
            <span>Data synced {formatSyncTime(status.data.last_sync_at)}</span>
          )}
        </>
      )}
    </div>
  )
}
