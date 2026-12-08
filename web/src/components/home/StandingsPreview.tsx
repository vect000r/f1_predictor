import { Link } from 'react-router'
import { useDriverStandings, useStatus } from '../../api/queries'
import { formatPoints } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'
import Empty from '../states/Empty'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const PREVIEW_ROWS = 5
const NO_STANDINGS_TEXT = 'No standings yet.'

export default function StandingsPreview() {
  const status = useStatus()
  const standings = useDriverStandings(status.data?.standings_season ?? undefined)
  if (status.isPending) return <Loading />
  if (status.isError) return <ErrorMessage />
  const body = () => {
    if (status.data.standings_season === null) return <Empty message={NO_STANDINGS_TEXT} />
    if (standings.isPending) return <Loading />
    if (standings.isError) return <ErrorMessage />
    const rows = standings.data.standings.slice(0, PREVIEW_ROWS)
    if (rows.length === 0) return <Empty message={NO_STANDINGS_TEXT} />
    return (
      <ol className="space-y-1">
        {rows.map(({ position, driver, constructor, points }) => (
          <li key={driver.id} className="flex items-center gap-2">
            <span className="w-6 font-bold">{position ?? '-'}</span>
            <DriverAvatar driver={driver} constructor={constructor} size={28} />
            <span>
              {driver.given_name} {driver.family_name}
            </span>
            <span className="ml-auto">{formatPoints(points)} pts</span>
          </li>
        ))}
      </ol>
    )
  }
  return (
    <section aria-labelledby="standings-preview-heading" className="space-y-2">
      <h2 id="standings-preview-heading" className="text-xl font-bold">
        Driver standings
      </h2>
      {body()}
      <Link to="/standings" className="underline hover:text-pennred">
        Full standings
      </Link>
    </section>
  )
}
