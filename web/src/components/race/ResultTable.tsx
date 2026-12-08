import type { ResultRow } from '../../api/types'
import { formatPoints, formatPosition } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'

const PROVISIONAL_TITLE = 'Provisional data from OpenF1; official results follow'
const OPENF1_SOURCE = 'openf1'
const NO_VALUE = '-'

function positionsGained({ grid, position }: ResultRow): string {
  if (grid === null || position === null || grid <= 0) return ''
  const gained = grid - position
  return gained > 0 ? `+${gained}` : String(gained)
}

interface ResultTableProps {
  rows: ResultRow[]
  label: string
}

export default function ResultTable({ rows, label }: ResultTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left" aria-label={label}>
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
              Grid
            </th>
            <th scope="col" className="p-2 text-right">
              +/-
            </th>
            <th scope="col" className="p-2 text-right">
              Points
            </th>
            <th scope="col" className="p-2">
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.driver.id} className="border-b border-jet/10">
              <td className="p-2">{formatPosition(row.position, row.position_text)}</td>
              <td className="p-2">
                <span className="flex items-center gap-2">
                  <DriverAvatar driver={row.driver} constructor={row.constructor} size={28} />
                  {row.driver.given_name} {row.driver.family_name}
                  {row.driver.code && (
                    <span className="text-sm text-jet/70">{row.driver.code}</span>
                  )}
                </span>
              </td>
              <td className="p-2">{row.constructor.name}</td>
              <td className="p-2 text-right">{row.grid ?? NO_VALUE}</td>
              <td className="p-2 text-right">{positionsGained(row)}</td>
              <td className="p-2 text-right">{formatPoints(row.points)}</td>
              <td className="p-2">
                {row.status ?? NO_VALUE}
                {row.source === OPENF1_SOURCE && (
                  <span
                    title={PROVISIONAL_TITLE}
                    className="ml-2 border border-caramel px-1 text-xs font-bold text-jet"
                  >
                    Provisional
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
