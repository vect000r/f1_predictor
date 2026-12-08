import { Link } from 'react-router'
import type { DriverSeasonResult } from '../../api/types'
import { formatPoints, formatPosition } from '../../lib/format'

const NO_VALUE = '-'

interface DriverResultsTableProps {
  results: DriverSeasonResult[]
  season: number
}

function totalPoints(results: DriverSeasonResult[]): number {
  return results.reduce((sum, result) => sum + result.points + (result.sprint_points ?? 0), 0)
}

export default function DriverResultsTable({ results, season }: DriverResultsTableProps) {
  return (
    <table className="w-full text-left">
      <thead>
        <tr className="border-b border-jet/20">
          <th scope="col" className="p-2">Round</th>
          <th scope="col" className="p-2">Race</th>
          <th scope="col" className="p-2">Qualifying</th>
          <th scope="col" className="p-2">Grid</th>
          <th scope="col" className="p-2">Finish</th>
          <th scope="col" className="p-2 text-right">Points</th>
          <th scope="col" className="p-2 text-right">Sprint points</th>
        </tr>
      </thead>
      <tbody>
        {results.map((result) => (
          <tr key={result.round} className="border-b border-jet/10">
            <td className="p-2">{result.round}</td>
            <td className="p-2">
              <Link to={`/races/${season}/${result.round}`} className="underline hover:text-pennred">
                {result.race_name}
              </Link>
            </td>
            <td className="p-2">
              {result.qualifying_position === null ? NO_VALUE : `P${result.qualifying_position}`}
            </td>
            <td className="p-2">{result.grid ?? NO_VALUE}</td>
            <td className="p-2">{formatPosition(result.position, result.position_text)}</td>
            <td className="p-2 text-right">{formatPoints(result.points)}</td>
            <td className="p-2 text-right">
              {result.sprint_points === null ? NO_VALUE : formatPoints(result.sprint_points)}
            </td>
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr className="font-bold">
          <th scope="row" colSpan={5} className="p-2 text-left">Total</th>
          <td colSpan={2} className="p-2 text-right">{formatPoints(totalPoints(results))}</td>
        </tr>
      </tfoot>
    </table>
  )
}
