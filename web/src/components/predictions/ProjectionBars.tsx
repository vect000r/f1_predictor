import { useState } from 'react'
import type { ChampionshipPredictionEntry } from '../../api/types'
import {
  formatPointsRange,
  formatProbability,
  toProjectionRows,
  type ProjectionRow,
} from '../../lib/predictionViz'

const TOP_COUNT = 10
const POINTS_DECIMALS = 1

function points(value: number): string {
  return value.toFixed(POINTS_DECIMALS)
}

function width(share: number): string {
  return `${share * 100}%`
}

function Bar({ row, isFinal }: { row: ProjectionRow; isFinal: boolean }) {
  const solid = isFinal ? row.projectedShare : row.currentShare
  return (
    <div aria-hidden="true" className="relative h-4">
      <div
        data-bar="current"
        className="absolute inset-y-0 left-0 bg-jet"
        style={{ width: width(solid) }}
      />
      {!isFinal && (
        <div
          data-bar="projected"
          className="absolute inset-y-0 border border-l-0 border-jet"
          style={{
            left: width(row.currentShare),
            width: width(Math.max(0, row.projectedShare - row.currentShare)),
          }}
        />
      )}
    </div>
  )
}

function Odds({ entry }: { entry: ChampionshipPredictionEntry }) {
  const { p_title, points_p10, points_p90 } = entry
  if (p_title == null || points_p10 == null || points_p90 == null) return null
  return (
    <p className="pl-11 text-sm tabular-nums">
      Title chance{' '}
      <strong className="font-display text-lg font-black text-pennred">
        {formatProbability(p_title)}
      </strong>{' '}
      · 8 in 10 simulations end on{' '}
      {formatPointsRange(points_p10, points_p90)} points
    </p>
  )
}

interface ProjectionBarsProps {
  entries: ChampionshipPredictionEntry[]
  isFinal: boolean
}

export default function ProjectionBars({ entries, isFinal }: ProjectionBarsProps) {
  const [showAll, setShowAll] = useState(false)
  const rows = toProjectionRows(entries)
  const visible = showAll ? rows : rows.slice(0, TOP_COUNT)
  return (
    <div className="space-y-3">
      {!isFinal && <p>Solid bar: points now. Outline: projected points.</p>}
      <ol aria-label="Championship order" className="border-t border-jet">
        {visible.map((row) => {
          const { driver, projected_position, current_points, projected_points } = row.entry
          return (
            <li key={driver.id} className="space-y-1 border-b border-dotted border-jet/40 py-2">
              <div className="flex items-baseline gap-3 tabular-nums">
                <span className="w-8 shrink-0 font-display text-xl font-black text-pennred">
                  {projected_position}
                </span>
                <span className="min-w-0 flex-1 font-display font-bold">
                  {driver.given_name} {driver.family_name}
                </span>
                {!isFinal && <span className="text-sm">{points(current_points)} now</span>}
                <span className="font-semibold">
                  {points(projected_points)} {isFinal ? 'points' : 'projected'}
                </span>
              </div>
              <Bar row={row} isFinal={isFinal} />
              {!isFinal && <Odds entry={row.entry} />}
            </li>
          )
        })}
      </ol>
      {rows.length > TOP_COUNT && (
        <button
          type="button"
          aria-pressed={showAll}
          onClick={() => setShowAll(!showAll)}
          className="border border-jet px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] aria-pressed:bg-jet aria-pressed:text-paper"
        >
          Show all drivers
        </button>
      )}
    </div>
  )
}
