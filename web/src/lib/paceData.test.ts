import { describe, expect, it } from 'vitest'
import {
  FAST_DRIVER,
  IDLE_DRIVER,
  PRACTICE_ONE,
  PRACTICE_TWO,
  QUALIFYING_PACE,
  SLOW_DRIVER,
  pace,
  stint,
} from '../test/pace'
import {
  compoundsIn,
  defaultDegradationIds,
  formatCompound,
  formatGap,
  formatLapTime,
  formatSlope,
  latestSessionType,
  practiceSessions,
  sessionLabel,
  toPaceRows,
  toStintLines,
} from './paceData'

describe('practiceSessions', () => {
  it('keeps practice sessions that have long-run pace, in order', () => {
    const empty = { type: 'practice_3', drivers: [pace({ driver: IDLE_DRIVER, long_run_pace_gap_ms: null })] }

    const kept = practiceSessions([PRACTICE_ONE, PRACTICE_TWO, empty, QUALIFYING_PACE])

    expect(kept.map(({ type }) => type)).toEqual(['practice_1', 'practice_2'])
  })

  it('names the latest one', () => {
    expect(latestSessionType([PRACTICE_ONE, PRACTICE_TWO])).toBe('practice_2')
    expect(latestSessionType([])).toBeNull()
  })

  it('labels sessions', () => {
    expect(sessionLabel('practice_2')).toBe('Practice 2')
    expect(sessionLabel('qualifying')).toBe('Qualifying')
  })
})

describe('toPaceRows', () => {
  it('sorts fastest first, drops drivers without pace and flags the fastest', () => {
    const rows = toPaceRows(PRACTICE_TWO.drivers)

    expect(rows.map((row) => row.id)).toEqual(['fast', 'mid', 'slow'])
    expect(rows.map((row) => row.isFastest)).toEqual([true, false, false])
  })

  it('scales bars to the widest gap with a visible minimum for the fastest', () => {
    const rows = toPaceRows(PRACTICE_TWO.drivers)

    expect(rows.map((row) => row.barPercent)).toEqual([2, 50, 100])
  })

  it('uses the code, the family name and the team name', () => {
    const [first, second] = toPaceRows(PRACTICE_TWO.drivers)

    expect(first).toMatchObject({ label: 'FAS', fullName: 'Fay Fast', team: 'Red Team' })
    expect(second).toMatchObject({ label: 'Middle', team: 'Unknown' })
  })

  it('gives a minimal bar to everyone when all gaps are zero', () => {
    const rows = toPaceRows([pace({ driver: FAST_DRIVER }), pace({ driver: SLOW_DRIVER })])

    expect(rows.map((row) => row.barPercent)).toEqual([2, 2])
  })
})

describe('formatting', () => {
  it('shows gaps in seconds with three decimals and a sign', () => {
    expect(formatGap(345)).toBe('+0.345')
    expect(formatGap(1200)).toBe('+1.200')
  })

  it('formats lap times, slopes and compounds', () => {
    expect(formatLapTime(90250)).toBe('90.3')
    expect(formatSlope(-35)).toBe('-0.035')
    expect(formatCompound('INTERMEDIATE')).toBe('Intermediate')
  })
})

describe('defaultDegradationIds', () => {
  it('takes up to six of the fastest drivers that have stints', () => {
    const drivers = Array.from({ length: 8 }, (_, index) =>
      pace({
        driver: { id: `d${index}`, code: `D${index}`, given_name: 'G', family_name: 'F' },
        long_run_pace_gap_ms: index * 10,
      }),
    )

    expect(defaultDegradationIds(drivers)).toEqual(['d0', 'd1', 'd2', 'd3', 'd4', 'd5'])
  })

  it('skips drivers without stints', () => {
    expect(defaultDegradationIds(PRACTICE_TWO.drivers)).toEqual(['fast', 'slow'])
  })
})

describe('toStintLines', () => {
  it('draws one line per stint from intercept and slope over the tyre ages', () => {
    const driver = pace({
      driver: FAST_DRIVER,
      stints: [
        stint({ compound: 'SOFT', intercept_ms: 90000, slope_ms_per_lap: 100, tyre_age_start: 1, tyre_age_end: 5 }),
        stint({ compound: 'HARD', intercept_ms: 91000, slope_ms_per_lap: 20, tyre_age_start: 0, tyre_age_end: 10 }),
      ],
    })

    const lines = toStintLines([driver], ['fast'])

    expect(lines).toHaveLength(2)
    expect(lines[0].points).toEqual([
      { age: 1, ms: 90100 },
      { age: 5, ms: 90500, label: 'FAS · Soft' },
    ])
    expect(lines[1].points[1]).toEqual({ age: 10, ms: 91200, label: 'FAS · Hard' })
  })

  it('leaves out drivers that are not selected', () => {
    expect(toStintLines(PRACTICE_TWO.drivers, ['mid'])).toEqual([])
    expect(toStintLines(PRACTICE_TWO.drivers, ['slow'])).toHaveLength(1)
  })

  it('lists each compound once', () => {
    const lines = toStintLines(PRACTICE_TWO.drivers, ['fast', 'slow', 'mid'])

    expect(compoundsIn(lines)).toEqual(['HARD', 'MEDIUM'])
  })
})
