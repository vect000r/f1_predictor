import type { DriverPace, PaceStint, SessionPace } from '../api/types'

export const MILLISECONDS_PER_SECOND = 1000
export const MAX_DEGRADATION_DRIVERS = 6
export const DEGRADATION_DEFAULT_COUNT = MAX_DEGRADATION_DRIVERS
const MIN_BAR_PERCENT = 2
const PERCENT = 100
const PRACTICE_PREFIX = 'practice_'
const GAP_DECIMALS = 3
const SLOPE_DECIMALS = 3
const NO_NAME = 'Unknown'

export interface PaceRow {
  id: string
  label: string
  fullName: string
  team: string
  gapMs: number
  barPercent: number
  isFastest: boolean
}

export interface StintLine {
  key: string
  driverId: string
  label: string
  compound: string
  points: { age: number; ms: number; label?: string }[]
}

export function sessionLabel(type: string): string {
  const [name, number] = type.split('_')
  const title = name.charAt(0).toUpperCase() + name.slice(1)
  return number ? `${title} ${number}` : title
}

export function practiceSessions(sessions: SessionPace[]): SessionPace[] {
  return sessions.filter(
    ({ type, drivers }) =>
      type.startsWith(PRACTICE_PREFIX) &&
      drivers.some((driver) => driver.long_run_pace_gap_ms !== null),
  )
}

export function latestSessionType(sessions: SessionPace[]): string | null {
  return sessions.length === 0 ? null : sessions[sessions.length - 1].type
}

export function driverLabel({ driver }: DriverPace): string {
  return driver.code ?? driver.family_name
}

export function driverName({ driver }: DriverPace): string {
  return `${driver.given_name} ${driver.family_name}`
}

export function rankedByPace(drivers: DriverPace[]): DriverPace[] {
  return drivers
    .filter((driver) => driver.long_run_pace_gap_ms !== null)
    .sort(
      (first, second) =>
        (first.long_run_pace_gap_ms ?? 0) - (second.long_run_pace_gap_ms ?? 0) ||
        first.driver.id.localeCompare(second.driver.id),
    )
}

export function toPaceRows(drivers: DriverPace[]): PaceRow[] {
  const ranked = rankedByPace(drivers)
  const widest = Math.max(...ranked.map((driver) => driver.long_run_pace_gap_ms ?? 0), 0)
  return ranked.map((driver, index) => {
    const gapMs = driver.long_run_pace_gap_ms ?? 0
    return {
      id: driver.driver.id,
      label: driverLabel(driver),
      fullName: driverName(driver),
      team: driver.constructor?.name ?? NO_NAME,
      gapMs,
      barPercent: widest === 0 ? MIN_BAR_PERCENT : Math.max((gapMs / widest) * PERCENT, MIN_BAR_PERCENT),
      isFastest: index === 0,
    }
  })
}

export function formatGap(ms: number): string {
  return `+${(ms / MILLISECONDS_PER_SECOND).toFixed(GAP_DECIMALS)}`
}

export function formatLapTime(ms: number): string {
  return (ms / MILLISECONDS_PER_SECOND).toFixed(1)
}

export function formatSlope(msPerLap: number): string {
  return (msPerLap / MILLISECONDS_PER_SECOND).toFixed(SLOPE_DECIMALS)
}

export function formatCompound(compound: string): string {
  return compound.charAt(0).toUpperCase() + compound.slice(1).toLowerCase()
}

export function defaultDegradationIds(drivers: DriverPace[]): string[] {
  return rankedByPace(drivers)
    .filter((driver) => driver.stints.length > 0)
    .slice(0, DEGRADATION_DEFAULT_COUNT)
    .map((driver) => driver.driver.id)
}

function lapTimeAt(stint: PaceStint, age: number): number {
  return stint.intercept_ms + stint.slope_ms_per_lap * age
}

export function toStintLines(drivers: DriverPace[], selected: string[]): StintLine[] {
  return drivers
    .filter((driver) => selected.includes(driver.driver.id))
    .flatMap((driver) =>
      driver.stints.map((stint, index) => {
        const label = `${driverLabel(driver)} · ${formatCompound(stint.compound)}`
        return {
          key: `${driver.driver.id}-${index}`,
          driverId: driver.driver.id,
          label,
          compound: stint.compound,
          points: [
            { age: stint.tyre_age_start, ms: lapTimeAt(stint, stint.tyre_age_start) },
            { age: stint.tyre_age_end, ms: lapTimeAt(stint, stint.tyre_age_end), label },
          ],
        }
      }),
    )
}

export function compoundsIn(lines: StintLine[]): string[] {
  return [...new Set(lines.map((line) => line.compound))].sort()
}
