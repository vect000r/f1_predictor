import type {
  ChampionshipPredictionEntry,
  RacePredictionEntry,
  RacePredictionResponse,
} from '../api/types'

const BIG_MISS_PLACES = 5
const MINUS_SIGN = '−'
const PERCENT = 100
const SMALLEST_SHOWN_PROBABILITY = 0.01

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

export interface ProbabilityEntry extends RacePredictionEntry {
  p_win: number
  p_podium: number
  p_points: number
  p_dnf: number
  expected_position: number
}

function isProbabilityEntry(entry: RacePredictionEntry): entry is ProbabilityEntry {
  return [
    entry.p_win,
    entry.p_podium,
    entry.p_points,
    entry.p_dnf,
    entry.expected_position,
  ].every((value) => typeof value === 'number')
}

export function toProbabilityEntries({
  basis,
  entries,
}: Pick<RacePredictionResponse, 'basis' | 'entries'>): ProbabilityEntry[] {
  if (!basis?.startsWith('model') || !entries.every(isProbabilityEntry)) return []
  return entries.filter(isProbabilityEntry)
}

export type ProbabilitySort = 'expected' | 'win' | 'podium'

export function sortByProbability(
  entries: ProbabilityEntry[],
  sort: ProbabilitySort,
): ProbabilityEntry[] {
  const byPosition = (a: ProbabilityEntry, b: ProbabilityEntry) =>
    a.predicted_position - b.predicted_position
  const compare = {
    expected: byPosition,
    win: (a: ProbabilityEntry, b: ProbabilityEntry) => b.p_win - a.p_win || byPosition(a, b),
    podium: (a: ProbabilityEntry, b: ProbabilityEntry) =>
      b.p_podium - a.p_podium || byPosition(a, b),
  }
  return [...entries].sort(compare[sort])
}

export function formatProbability(probability: number): string {
  if (probability < SMALLEST_SHOWN_PROBABILITY) return '<1%'
  return `${Math.round(probability * PERCENT)}%`
}

export function formatPointsRange(low: number, high: number): string {
  return `${Math.round(low)}–${Math.round(high)}`
}
