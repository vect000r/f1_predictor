import type { QualifyingRow } from '../../api/types'
import DriverAvatar from '../DriverAvatar'
import EditorialTable from '../editorial/EditorialTable'

const NO_VALUE = '-'

interface QualifyingTableProps {
  rows: QualifyingRow[]
}

export default function QualifyingTable({ rows }: QualifyingTableProps) {
  return (
    <EditorialTable label="Qualifying">
      <thead>
        <tr>
          <th scope="col">Pos</th>
          <th scope="col">Driver</th>
          <th scope="col">Constructor</th>
          <th scope="col">Q1</th>
          <th scope="col">Q2</th>
          <th scope="col">Q3</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.driver.id}>
            <td className="font-display text-xl font-black">{row.position ?? NO_VALUE}</td>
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
            <td>{row.q1 ?? NO_VALUE}</td>
            <td>{row.q2 ?? NO_VALUE}</td>
            <td>{row.q3 ?? NO_VALUE}</td>
          </tr>
        ))}
      </tbody>
    </EditorialTable>
  )
}
