import { useDriverStandings, useStatus } from '../../api/queries'
import { formatPoints } from '../../lib/format'
import StandingsColumn from './StandingsColumn'

const PREVIEW_ROWS = 5

export default function StandingsPreview() {
  const status = useStatus()
  const standings = useDriverStandings(status.data?.standings_season ?? undefined)
  const items = (standings.data?.standings.slice(0, PREVIEW_ROWS) ?? []).map(
    ({ position, driver, points }) => ({
      key: driver.id,
      rank: position ?? '-',
      label: `${driver.given_name} ${driver.family_name}`,
      value: formatPoints(points),
      to: `/drivers/${driver.id}`,
    }),
  )
  return (
    <StandingsColumn
      title="Drivers"
      isLoading={status.isPending || standings.isLoading}
      isError={status.isError || standings.isError}
      items={items}
    />
  )
}
