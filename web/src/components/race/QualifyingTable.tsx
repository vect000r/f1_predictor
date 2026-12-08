import type { QualifyingRow } from '../../api/types'
import DriverAvatar from '../DriverAvatar'

const NO_VALUE = '-'

interface QualifyingTableProps {
  rows: QualifyingRow[]
}

export default function QualifyingTable({ rows }: QualifyingTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left" aria-label="Qualifying">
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
            <th scope="col" className="p-2">
              Q1
            </th>
            <th scope="col" className="p-2">
              Q2
            </th>
            <th scope="col" className="p-2">
              Q3
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.driver.id} className="border-b border-jet/10">
              <td className="p-2">{row.position ?? NO_VALUE}</td>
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
              <td className="p-2">{row.q1 ?? NO_VALUE}</td>
              <td className="p-2">{row.q2 ?? NO_VALUE}</td>
              <td className="p-2">{row.q3 ?? NO_VALUE}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
