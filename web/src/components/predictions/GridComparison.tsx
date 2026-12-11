import type { RacePredictionEntry } from '../../api/types'
import { formatDelta, toGridRows, type GridRow } from '../../lib/predictionViz'
import EditorialTable from '../editorial/EditorialTable'

const ROW_HEIGHT = 36
const SVG_WIDTH = 100
const HEADING_CLASS =
  'border-b border-jet pb-2 text-[11px] font-semibold uppercase tracking-[0.2em]'

function rowCentre(index: number): number {
  return index * ROW_HEIGHT + ROW_HEIGHT / 2
}

function name({ driver }: RacePredictionEntry): string {
  return `${driver.given_name} ${driver.family_name}`
}

function DriverRow({ position, row }: { position: number | null; row: GridRow }) {
  return (
    <li
      className={`flex items-center gap-2 border-b border-dotted border-jet/40 ${row.isExact ? 'font-semibold' : ''}`}
      style={{ height: ROW_HEIGHT }}
    >
      <span className="w-9 shrink-0 font-display text-lg font-black">
        {position === null ? '-' : `P${position}`}
      </span>
      <span className="truncate">{row.entry.driver.family_name}</span>
    </li>
  )
}

function Delta({ row }: { row: GridRow }) {
  return (
    <span className={row.isExact ? 'font-semibold text-pennred' : undefined}>
      {formatDelta(row.delta)}
    </span>
  )
}

function Connectors({ rows }: { rows: GridRow[] }) {
  const height = rows.length * ROW_HEIGHT
  return (
    <svg
      data-testid="connectors"
      width="100%"
      height={height}
      viewBox={`0 0 ${SVG_WIDTH} ${height}`}
      preserveAspectRatio="none"
    >
      {rows
        .filter((row) => row.delta !== null)
        .map((row) => (
          <line
            key={row.entry.driver.id}
            x1={0}
            y1={rowCentre(row.predictedIndex)}
            x2={SVG_WIDTH}
            y2={rowCentre(row.actualIndex)}
            stroke={row.isBigMiss ? 'var(--color-pennred)' : 'var(--color-jet)'}
            strokeWidth={1}
            vectorEffect="non-scaling-stroke"
          />
        ))}
    </svg>
  )
}

function Diagram({ rows, completed }: { rows: GridRow[]; completed: boolean }) {
  const finishingOrder = [...rows].sort((a, b) => a.actualIndex - b.actualIndex)
  return (
    <div aria-hidden="true" className="hidden grid-cols-[1fr_5rem_1fr] md:grid">
      <p className={HEADING_CLASS}>Predicted</p>
      <p className="border-b border-jet" />
      <p className={HEADING_CLASS}>{completed ? 'Actual' : 'Result after the race'}</p>
      <ol>
        {rows.map((row) => (
          <DriverRow key={row.entry.driver.id} position={row.entry.predicted_position} row={row} />
        ))}
      </ol>
      <div>{completed && <Connectors rows={rows} />}</div>
      <ol>
        {completed &&
          finishingOrder.map((row) => (
            <li key={row.entry.driver.id} className="flex items-center gap-2">
              <ul className="min-w-0 flex-1">
                <DriverRow position={row.entry.actual_position} row={row} />
              </ul>
              <span className="w-8 shrink-0 text-right">
                <Delta row={row} />
              </span>
            </li>
          ))}
      </ol>
    </div>
  )
}

function List({ rows, completed }: { rows: GridRow[]; completed: boolean }) {
  return (
    <div className="md:sr-only [&_td]:!pr-2 [&_th]:!pr-2">
      <EditorialTable label="Predicted race order">
        <thead>
          <tr>
            <th scope="col" aria-label="Predicted">
              Pred.
            </th>
            <th scope="col">Driver</th>
            {completed && <th scope="col">Actual</th>}
            {completed && (
              <th scope="col" aria-label="Difference" className="whitespace-nowrap">
                +/−
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.entry.driver.id} className={row.isExact ? 'font-semibold' : undefined}>
              <td className="font-display text-xl font-black">{row.entry.predicted_position}</td>
              <td>
                {name(row.entry)}
                {row.entry.constructor && (
                  <span className="block text-[11px] uppercase tracking-[0.2em]">
                    {row.entry.constructor.name}
                  </span>
                )}
              </td>
              {completed && <td>{row.entry.actual_position ?? '-'}</td>}
              {completed && (
                <td>
                  <Delta row={row} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </EditorialTable>
    </div>
  )
}

interface GridComparisonProps {
  entries: RacePredictionEntry[]
  completed: boolean
}

export default function GridComparison({ entries, completed }: GridComparisonProps) {
  const rows = toGridRows(entries)
  if (rows.length === 0) return null
  return (
    <>
      <Diagram rows={rows} completed={completed} />
      <List rows={rows} completed={completed} />
    </>
  )
}
