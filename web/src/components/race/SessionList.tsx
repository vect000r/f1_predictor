import type { SessionRef } from '../../api/types'
import { formatDateTime } from '../../lib/format'
import { SESSION_LABELS } from '../../lib/sessions'

const UNSCHEDULED_TEXT = 'Time to be confirmed'

interface SessionListProps {
  sessions: SessionRef[]
}

export default function SessionList({ sessions }: SessionListProps) {
  return (
    <ul className="border-t border-jet">
      {sessions.map(({ kind, starts_at }) => (
        <li
          key={kind}
          className="flex flex-wrap items-baseline justify-between gap-x-4 border-b border-dotted border-jet/40 py-2"
        >
          <span className="font-display text-lg font-bold">{SESSION_LABELS[kind]}</span>
          {starts_at === null ? (
            <span>{UNSCHEDULED_TEXT}</span>
          ) : (
            <time dateTime={starts_at} className="flex flex-wrap gap-x-4 tabular-nums">
              <span>{formatDateTime(starts_at, { timeZone: 'UTC' })} UTC</span>
              <span>{formatDateTime(starts_at)} local</span>
            </time>
          )}
        </li>
      ))}
    </ul>
  )
}
