import type { ResultRow } from '../../api/types'
import { formatPoints, formatPosition } from '../../lib/format'
import DriverAvatar from '../DriverAvatar'
import BigNumeral from '../editorial/BigNumeral'
import EditorialTable from '../editorial/EditorialTable'

const PROVISIONAL_TITLE = 'Provisional data from OpenF1; official results follow'
const OPENF1_SOURCE = 'openf1'
const NO_VALUE = '-'

function positionsGained({ grid, position }: ResultRow): string {
  if (grid === null || position === null || grid <= 0) return ''
  const gained = grid - position
  return gained > 0 ? `+${gained}` : String(gained)
}

function WinnerBlock({ winner, label }: { winner: ResultRow; label: string }) {
  return (
    <div
      role="group"
      aria-label={`${label} winner`}
      className="mb-4 flex flex-wrap items-end gap-x-6 gap-y-2"
    >
      <BigNumeral prefix="P">1</BigNumeral>
      <div>
        <p className="font-display text-[32px] font-black leading-tight">
          {winner.driver.given_name} {winner.driver.family_name}
        </p>
        <p className="font-semibold uppercase tracking-[0.2em]">{winner.constructor.name}</p>
        <p className="tabular-nums">{formatPoints(winner.points)} points</p>
      </div>
    </div>
  )
}

interface ResultTableProps {
  rows: ResultRow[]
  label: string
}

export default function ResultTable({ rows, label }: ResultTableProps) {
  const winner = rows.find((row) => row.position === 1)
  return (
    <>
      {winner && <WinnerBlock winner={winner} label={label} />}
      <EditorialTable label={label}>
        <thead>
          <tr>
            <th scope="col">Pos</th>
            <th scope="col">Driver</th>
            <th scope="col">Constructor</th>
            <th scope="col" className="text-right">Grid</th>
            <th scope="col" className="text-right">+/-</th>
            <th scope="col" className="text-right">Points</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.driver.id}>
              <td className="font-display text-xl font-black">
                {formatPosition(row.position, row.position_text)}
              </td>
              <td>
                <span className="flex items-center gap-2 whitespace-nowrap">
                  <DriverAvatar driver={row.driver} constructor={row.constructor} size={28} />
                  {row.driver.given_name} {row.driver.family_name}
                  {row.driver.code && (
                    <span className="text-[11px] font-semibold tracking-[0.2em]">
                      {row.driver.code}
                    </span>
                  )}
                </span>
              </td>
              <td>{row.constructor.name}</td>
              <td className="text-right">{row.grid ?? NO_VALUE}</td>
              <td className="text-right">{positionsGained(row)}</td>
              <td className="text-right">{formatPoints(row.points)}</td>
              <td>
                {row.status ?? NO_VALUE}
                {row.source === OPENF1_SOURCE && (
                  <span
                    title={PROVISIONAL_TITLE}
                    className="ml-2 border border-caramel px-1 text-[11px] font-semibold uppercase tracking-[0.2em]"
                  >
                    Provisional
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </EditorialTable>
    </>
  )
}
