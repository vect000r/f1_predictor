import { Link } from 'react-router'
import type { DriverSeasonResult } from '../../api/types'
import { formatPoints, formatPosition } from '../../lib/format'
import EditorialTable from '../editorial/EditorialTable'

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
    <EditorialTable label="Season results">
      <thead>
        <tr>
          <th scope="col">Round</th>
          <th scope="col">Race</th>
          <th scope="col">Qualifying</th>
          <th scope="col">Grid</th>
          <th scope="col">Finish</th>
          <th scope="col" className="text-right">Points</th>
          <th scope="col" className="text-right">Sprint points</th>
        </tr>
      </thead>
      <tbody>
        {results.map((result) => (
          <tr key={result.round}>
            <td>{result.round}</td>
            <td>
              <Link to={`/races/${season}/${result.round}`} className="underline hover:text-pennred">
                {result.race_name}
              </Link>
            </td>
            <td>
              {result.qualifying_position === null ? NO_VALUE : `P${result.qualifying_position}`}
            </td>
            <td>{result.grid ?? NO_VALUE}</td>
            <td>{formatPosition(result.position, result.position_text)}</td>
            <td className="text-right">{formatPoints(result.points)}</td>
            <td className="text-right">
              {result.sprint_points === null ? NO_VALUE : formatPoints(result.sprint_points)}
            </td>
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr className="font-bold">
          <th scope="row" colSpan={5} className="text-left">Total</th>
          <td colSpan={2} className="text-right">{formatPoints(totalPoints(results))}</td>
        </tr>
      </tfoot>
    </EditorialTable>
  )
}
