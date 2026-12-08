import { useStatus } from '../../api/queries'
import { formatDateTime, formatRelative } from '../../lib/format'
import { SESSION_LABELS } from '../../lib/sessions'
import ErrorMessage from '../states/ErrorMessage'
import Empty from '../states/Empty'
import Loading from '../states/Loading'

const NO_EVENT_TEXT = 'No upcoming sessions scheduled yet.'

interface NextEventCardProps {
  now?: Date
}

export default function NextEventCard({ now = new Date() }: NextEventCardProps) {
  const { data, isError, isPending } = useStatus()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />
  const event = data.next_event
  return (
    <section aria-labelledby="next-event-heading" className="space-y-1">
      <h2 id="next-event-heading" className="text-xl font-bold">
        Next event
      </h2>
      {event === null ? (
        <Empty message={NO_EVENT_TEXT} />
      ) : (
        <>
          <p className="font-bold">{event.race_name}</p>
          <p>
            {SESSION_LABELS[event.session]} ·{' '}
            <time dateTime={event.starts_at}>{formatDateTime(event.starts_at)}</time>
          </p>
          <p>{formatRelative(event.starts_at, now)}</p>
        </>
      )}
    </section>
  )
}
