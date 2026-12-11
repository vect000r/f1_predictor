import type { DriverPace } from '../../api/types'
import { formatGap, toPaceRows } from '../../lib/paceData'

export default function PaceChart({ drivers, label }: { drivers: DriverPace[]; label: string }) {
  const rows = toPaceRows(drivers)
  return (
    <table aria-label={label} className="w-full table-fixed border-collapse text-left tabular-nums">
      <thead>
        <tr className="border-b border-jet text-[11px] uppercase tracking-[0.2em]">
          <th scope="col" className="w-28 py-2 pr-3 font-semibold md:w-44">
            Driver
          </th>
          <th scope="col" className="hidden py-2 pr-3 font-semibold md:table-cell md:w-40">
            Team
          </th>
          <th scope="col" className="w-20 py-2 pr-3 text-right font-semibold">
            Gap, s
          </th>
          <th scope="col" className="py-2 font-semibold">
            <span className="sr-only">Gap to the fastest</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id} className="border-b border-dotted border-jet/40">
            <th scope="row" className="py-2 pr-3 font-normal">
              <abbr title={row.fullName} className="no-underline">
                {row.label}
              </abbr>
            </th>
            <td className="hidden py-2 pr-3 text-jet md:table-cell">{row.team}</td>
            <td className={`py-2 pr-3 text-right ${row.isFastest ? 'font-semibold text-pennred' : ''}`}>
              {row.isFastest ? 'Fastest' : formatGap(row.gapMs)}
            </td>
            <td className="py-2" aria-hidden="true">
              <span
                data-bar="pace"
                className={`block h-2 ${row.isFastest ? 'bg-pennred' : 'bg-jet'}`}
                style={{ width: `${row.barPercent}%` }}
              />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
