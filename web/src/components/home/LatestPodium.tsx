import { useRace, useStatus } from '../../api/queries'
import { formatPoints } from '../../lib/format'
import RankedList from '../editorial/RankedList'
import SectionTitle from '../editorial/SectionTitle'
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
    <section aria-labelledby="latest-podium-heading" className="border-t border-jet pt-6">
      <SectionTitle id="latest-podium-heading">Latest podium · {race.data.name}</SectionTitle>
      <RankedList
        items={podium.map(({ position, driver, points }) => ({
          key: driver.id,
          rank: position,
          label: `${driver.given_name} ${driver.family_name}`,
          value: `${formatPoints(points)} pts`,
        }))}
      />
    </section>
  )
}
