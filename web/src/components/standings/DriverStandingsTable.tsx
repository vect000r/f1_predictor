import type { DriverStandingRow } from '../../api/types'
import { formatPoints } from '../../lib/format'
import EditorialTable from '../editorial/EditorialTable'
import Stat from '../motion/Stat'

const NO_VALUE = '-'

interface DriverStandingsTableProps {
  standings: DriverStandingRow[]
}

export default function DriverStandingsTable({ standings }: DriverStandingsTableProps) {
  return (
    <EditorialTable label="Driver standings">
      <thead>
        <tr>
          <th scope="col">Pos</th>
          <th scope="col">Driver</th>
          <th scope="col" className="text-right">Points</th>
          <th scope="col" className="text-right">Wins</th>
        </tr>
      </thead>
      <tbody>
        {standings.map(({ position, driver, constructor, points, wins }, index) => (
          <tr key={driver.id}>
            <td className="font-display text-xl font-black text-pennred">{position ?? NO_VALUE}</td>
            <td>
              <span className="block font-display font-bold">
                {driver.given_name} {driver.family_name}
              </span>
              <span className="block text-[11px] font-semibold uppercase tracking-[0.2em]">
                {constructor?.name ?? NO_VALUE}
              </span>
            </td>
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
