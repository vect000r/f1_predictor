import type { ConstructorStandingRow } from '../../api/types'
import { formatPoints } from '../../lib/format'
import EditorialTable from '../editorial/EditorialTable'
import Stat from '../motion/Stat'

const NO_VALUE = '-'

interface ConstructorStandingsTableProps {
  standings: ConstructorStandingRow[]
}

export default function ConstructorStandingsTable({ standings }: ConstructorStandingsTableProps) {
  return (
    <EditorialTable label="Constructor standings">
      <thead>
        <tr>
          <th scope="col">Pos</th>
          <th scope="col">Constructor</th>
          <th scope="col" className="text-right">Points</th>
          <th scope="col" className="text-right">Wins</th>
        </tr>
      </thead>
      <tbody>
        {standings.map(({ position, constructor, points, wins }, index) => (
          <tr key={constructor.id}>
            <td className="font-display text-xl font-black text-pennred">{position ?? NO_VALUE}</td>
            <td className="font-display font-bold">{constructor.name}</td>
            <td className="text-right font-semibold">
              {index === 0 ? (
                <Stat value={points} decimals={Number.isInteger(points) ? 0 : 1} />
              ) : (
                formatPoints(points)
              )}
            </td>
            <td className="text-right">{wins}</td>
          </tr>
        ))}
      </tbody>
    </EditorialTable>
  )
}
