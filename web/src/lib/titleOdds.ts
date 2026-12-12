import type { TitleOddsRound } from '../api/types'
import type { ChartRow } from './chartData'

export type TitleKind = 'drivers' | 'constructors'

export const LABELLED_LINE_COUNT = 4
export const TABLE_COLUMN_COUNT = 10

function oddsOf(round: TitleOddsRound, kind: TitleKind): [string, number][] {
  return kind === 'drivers'
    ? round.drivers.map(({ driver_id, p_title }) => [driver_id, p_title])
    : round.constructors.map(({ constructor_id, p_title }) => [constructor_id, p_title])
}

export function rankByLatestOdds(rounds: TitleOddsRound[], kind: TitleKind): string[] {
  const latest = new Map<string, number>()
  for (const round of rounds) {
    for (const [id, odds] of oddsOf(round, kind)) latest.set(id, odds)
  }
  return [...latest.keys()].sort(
    (first, second) =>
      (latest.get(second) ?? 0) - (latest.get(first) ?? 0) || first.localeCompare(second),
  )
}

export function toTitleRows(rounds: TitleOddsRound[], kind: TitleKind, ids: string[]): ChartRow[] {
  return rounds.map((round) => {
    const odds = new Map(oddsOf(round, kind))
    const row: ChartRow = { round: round.after_round }
    for (const id of ids) row[id] = odds.get(id) ?? null
    return row
  })
}

export function hasTitleOdds(rounds: TitleOddsRound[], kind: TitleKind): boolean {
  return rounds.some((round) => oddsOf(round, kind).length > 0)
}
