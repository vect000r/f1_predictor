import { useStatus } from '../../api/queries'
import { formatDateTime, formatRelative } from '../../lib/format'
import { SESSION_LABELS } from '../../lib/sessions'
import Kicker from '../editorial/Kicker'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

interface NextEventCardProps {
  now?: Date
}

export default function NextEventCard({ now = new Date() }: NextEventCardProps) {
  const { data, isError, isPending } = useStatus()
  if (isPending) return <Loading />
  if (isError) return <ErrorMessage />
  const event = data.next_event
  if (event === null) return null
  return (
    <section
      aria-label="Next event"
      className="flex flex-wrap items-baseline gap-x-6 gap-y-1 border-b border-jet py-4"
    >
      <Kicker>Next event</Kicker>
      <p className="font-display text-[22px] font-bold">{event.race_name}</p>
      <p>
        {SESSION_LABELS[event.session]} ·{' '}
        <time dateTime={event.starts_at}>{formatDateTime(event.starts_at)}</time>
      </p>
      <p className="font-semibold md:ml-auto">{formatRelative(event.starts_at, now)}</p>
    </section>
  )
}
