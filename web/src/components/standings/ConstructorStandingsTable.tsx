import type { ConstructorStandingRow } from '../../api/types'
import { constructorColor } from '../../lib/colors'
import { formatPoints } from '../../lib/format'

const NO_VALUE = '-'

interface ConstructorStandingsTableProps {
  standings: ConstructorStandingRow[]
}

export default function ConstructorStandingsTable({ standings }: ConstructorStandingsTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-jet/20">
            <th scope="col" className="p-2">
              Pos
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
          {standings.map(({ position, constructor, points, wins }) => (
            <tr key={constructor.id} className="border-b border-jet/10">
              <td className="p-2">{position ?? NO_VALUE}</td>
              <td className="p-2">
                <span className="flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="inline-block h-4 w-4 rounded-full"
                    style={{ backgroundColor: constructorColor(constructor.id).background }}
                  />
                  {constructor.name}
                </span>
              </td>
              <td className="p-2 text-right">{formatPoints(points)}</td>
              <td className="p-2 text-right">{wins}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
