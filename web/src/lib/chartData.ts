import type { DriverHistory, StandingsHistoryResponse } from '../api/types'

export type ChartRow = Record<string, number | null>

function finalPoints(driver: DriverHistory): number {
  const reached = driver.points.filter((points) => points !== null)
  return reached.length === 0 ? 0 : reached[reached.length - 1]
}

export function toChartRows(history: StandingsHistoryResponse): ChartRow[] {
  return history.rounds.map(({ round }, index) => {
    const row: ChartRow = { round }
    history.drivers.forEach(({ driver, points }) => {
      row[driver.id] = points[index] ?? null
    })
    return row
  })
}

export function pickTopDrivers(history: StandingsHistoryResponse, count: number): DriverHistory[] {
  return [...history.drivers].sort((a, b) => finalPoints(b) - finalPoints(a)).slice(0, count)
}

export function formatRoundTick(round: number | string): string {
  return `R${round}`
}

export interface TooltipValue {
  id: string
  points: number
}

export function rankTooltipValues(values: TooltipValue[], limit: number) {
  const ranked = [...values].sort((a, b) => b.points - a.points)
  return { shown: ranked.slice(0, limit), hidden: Math.max(ranked.length - limit, 0) }
}
