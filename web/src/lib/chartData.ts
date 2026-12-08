import type { ConstructorRef, DriverHistory, StandingsHistoryResponse } from '../api/types'
import { constructorColor } from './colors'

export type ChartRow = Record<string, number | null>

export interface LineStyle {
  color: string
  dashArray: string | undefined
}

const TEAMMATE_DASH = '5 3'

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

export function lineStyles(
  drivers: DriverHistory[],
  constructorsByDriver: Record<string, ConstructorRef | null | undefined>,
): Record<string, LineStyle> {
  const seen = new Set<string>()
  const styles: Record<string, LineStyle> = {}
  drivers.forEach(({ driver }) => {
    const constructorId = constructorsByDriver[driver.id]?.id
    const isSecond = constructorId !== undefined && seen.has(constructorId)
    if (constructorId !== undefined) seen.add(constructorId)
    styles[driver.id] = {
      color: constructorColor(constructorId).background,
      dashArray: isSecond ? TEAMMATE_DASH : undefined,
    }
  })
  return styles
}
