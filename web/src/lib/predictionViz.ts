import type { ChampionshipPredictionEntry, RacePredictionEntry } from '../api/types'

const BIG_MISS_PLACES = 5
const MINUS_SIGN = '−'

export interface GridRow {
  entry: RacePredictionEntry
  predictedIndex: number
  actualIndex: number
  delta: number | null
  isExact: boolean
  isBigMiss: boolean
}

export function toGridRows(entries: RacePredictionEntry[]): GridRow[] {
  const predicted = [...entries].sort((a, b) => a.predicted_position - b.predicted_position)
  const actual = [...predicted].sort(
    (a, b) => (a.actual_position ?? Infinity) - (b.actual_position ?? Infinity) || 0,
  )
  return predicted.map((entry, predictedIndex) => {
    const delta =
      entry.actual_position === null ? null : entry.actual_position - entry.predicted_position
    return {
      entry,
      predictedIndex,
      actualIndex: actual.indexOf(entry),
      delta,
      isExact: delta === 0,
      isBigMiss: delta !== null && Math.abs(delta) >= BIG_MISS_PLACES,
    }
  })
}

export function formatDelta(delta: number | null): string {
  if (delta === null) return '-'
  if (delta === 0) return '='
  return delta > 0 ? `+${delta}` : `${MINUS_SIGN}${Math.abs(delta)}`
}

export interface ProjectionRow {
  entry: ChampionshipPredictionEntry
  currentShare: number
  projectedShare: number
}

export function toProjectionRows(entries: ChampionshipPredictionEntry[]): ProjectionRow[] {
  const scale = Math.max(
    0,
    ...entries.flatMap((entry) => [entry.current_points, entry.projected_points]),
  )
  const share = (points: number) => (scale === 0 ? 0 : points / scale)
  return [...entries]
    .sort(
      (a, b) =>
        a.projected_position - b.projected_position || b.projected_points - a.projected_points,
    )
    .map((entry) => ({
      entry,
      currentShare: share(entry.current_points),
      projectedShare: share(entry.projected_points),
    }))
}
