import type { SessionKind, SessionRef } from '../../api/types'
import { formatDateTime } from '../../lib/format'

const SESSION_LABELS: Record<SessionKind, string> = {
  qualifying: 'Qualifying',
  sprint_qualifying: 'Sprint qualifying',
  sprint: 'Sprint',
  race: 'Race',
}
const UNSCHEDULED_TEXT = 'Time to be confirmed'

interface SessionListProps {
  sessions: SessionRef[]
}

export default function SessionList({ sessions }: SessionListProps) {
  return (
    <ul className="space-y-1">
      {sessions.map(({ kind, starts_at }) => (
        <li key={kind} className="flex flex-wrap gap-x-2">
          <span className="font-bold">{SESSION_LABELS[kind]}</span>
          {starts_at === null ? (
            <span>{UNSCHEDULED_TEXT}</span>
          ) : (
            <time dateTime={starts_at}>{formatDateTime(starts_at)}</time>
          )}
        </li>
      ))}
    </ul>
  )
}
