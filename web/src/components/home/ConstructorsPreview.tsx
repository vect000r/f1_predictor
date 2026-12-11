import { useConstructorStandings, useStatus } from '../../api/queries'
import { formatPoints } from '../../lib/format'
import StandingsColumn from './StandingsColumn'

const PREVIEW_ROWS = 5

export default function ConstructorsPreview() {
  const status = useStatus()
  const standings = useConstructorStandings(status.data?.standings_season ?? undefined)
  const items = (standings.data?.standings.slice(0, PREVIEW_ROWS) ?? []).map(
    ({ position, constructor, points }) => ({
      key: constructor.id,
      rank: position ?? '-',
      label: constructor.name,
      value: formatPoints(points),
      to: '/standings',
    }),
  )
  return (
    <StandingsColumn
      title="Constructors"
      isLoading={status.isPending || standings.isLoading}
      isError={status.isError || standings.isError}
      items={items}
    />
  )
}
