import { useRace, useStatus } from '../../api/queries'
import { formatPoints } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const PODIUM_PLACES = 3

export default function LatestPodium() {
  const status = useStatus()
  const season = status.data?.season ?? undefined
  const round = status.data?.latest_completed_round ?? undefined
  const race = useRace(season, round)
  if (status.isPending) return <Loading />
  if (status.isError) return <ErrorMessage />
  if (season === undefined || round === undefined) return null
  if (race.isPending) return <Loading />
  if (race.isError) return <ErrorMessage />
  const podium = race.data.results.race
    .filter((row) => row.position !== null)
    .sort((first, second) => (first.position ?? 0) - (second.position ?? 0))
    .slice(0, PODIUM_PLACES)
  return (
    <section aria-labelledby="latest-podium-heading" className="space-y-2">
      <h2 id="latest-podium-heading" className="text-xl font-bold">
        Latest podium · {race.data.name}
      </h2>
      <ol className="space-y-1">
        {podium.map(({ position, driver, constructor, points }) => (
          <li key={driver.id} className="flex items-center gap-2">
            <span className="w-6 font-bold">{position}</span>
            <DriverAvatar driver={driver} constructor={constructor} size={28} />
            <span>
              {driver.given_name} {driver.family_name}
            </span>
            <span className="ml-auto">{formatPoints(points)} pts</span>
          </li>
        ))}
      </ol>
    </section>
  )
}
