import type { DriverStandingRow } from '../../api/types'
import { formatPoints } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'

const NO_VALUE = '-'

interface DriverStandingsTableProps {
  standings: DriverStandingRow[]
}

export default function DriverStandingsTable({ standings }: DriverStandingsTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-jet/20">
            <th scope="col" className="p-2">
              Pos
            </th>
            <th scope="col" className="p-2">
              Driver
            </th>
            <th scope="col" className="p-2">
              Constructor
            </th>
            <th scope="col" className="p-2 text-right">
              Points
            </th>
            <th scope="col" className="p-2 text-right">
              Wins
            </th>
          </tr>
        </thead>
        <tbody>
          {standings.map(({ position, driver, constructor, points, wins }) => (
            <tr key={driver.id} className="border-b border-jet/10">
              <td className="p-2">{position ?? NO_VALUE}</td>
              <td className="p-2">
                <span className="flex items-center gap-2">
                  <DriverAvatar driver={driver} constructor={constructor} size={28} />
                  {driver.given_name} {driver.family_name}
                </span>
              </td>
              <td className="p-2">{constructor?.name ?? NO_VALUE}</td>
              <td className="p-2 text-right">{formatPoints(points)}</td>
              <td className="p-2 text-right">{wins}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
