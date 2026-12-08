import { describe, expect, it } from 'vitest'
import type { DriverHistory, StandingsHistoryResponse } from '../api/types'
import { constructorColor } from './colors'
import { lineStyles, pickTopDrivers, toChartRows } from './chartData'

function driver(id: string, points: (number | null)[]): DriverHistory {
  return { driver: { id, code: id.toUpperCase(), given_name: id, family_name: 'X' }, points }
}

const HISTORY: StandingsHistoryResponse = {
  season: 2031,
  rounds: [
    { round: 1, race_name: 'One' },
    { round: 2, race_name: 'Two' },
    { round: 3, race_name: 'Three' },
  ],
  drivers: [
    driver('low', [1, 2, 3]),
    driver('high', [25, 50, 75]),
    driver('late', [null, null, 10]),
  ],
}

describe('toChartRows', () => {
  it('builds one row per round and keeps missing points as null', () => {
    expect(toChartRows(HISTORY)).toEqual([
      { round: 1, low: 1, high: 25, late: null },
      { round: 2, low: 2, high: 50, late: null },
      { round: 3, low: 3, high: 75, late: 10 },
    ])
  })
})

describe('pickTopDrivers', () => {
  it('returns the leading drivers by latest points', () => {
    expect(pickTopDrivers(HISTORY, 2).map(({ driver }) => driver.id)).toEqual(['high', 'late'])
  })

  it('returns everyone when the count is larger', () => {
    expect(pickTopDrivers(HISTORY, 10)).toHaveLength(3)
  })
})

describe('lineStyles', () => {
  it('colours by constructor and dashes the second teammate only', () => {
    const team = { id: 'team_one', name: 'Team One' }
    const styles = lineStyles(HISTORY.drivers, { high: team, low: team, late: null })

    expect(styles.low).toEqual({
      color: constructorColor('team_one').background,
      dashArray: undefined,
    })
    expect(styles.high).toEqual({
      color: constructorColor('team_one').background,
      dashArray: '5 3',
    })
    expect(styles.late).toEqual({ color: constructorColor(null).background, dashArray: undefined })
  })
})
