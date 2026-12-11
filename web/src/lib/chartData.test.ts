import { describe, expect, it } from 'vitest'
import type { DriverHistory, StandingsHistoryResponse } from '../api/types'
import { formatRoundTick, pickTopDrivers, rankTooltipValues, toChartRows } from './chartData'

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

describe('formatRoundTick', () => {
  it('shows only the round number', () => {
    expect(formatRoundTick(7)).toBe('R7')
  })
})

describe('rankTooltipValues', () => {
  const values = [
    { id: 'low', points: 1 },
    { id: 'high', points: 9 },
    { id: 'mid', points: 5 },
  ]

  it('sorts by points and counts what is left out', () => {
    expect(rankTooltipValues(values, 2)).toEqual({
      shown: [values[1], values[2]],
      hidden: 1,
    })
  })

  it('hides nothing when everyone fits', () => {
    expect(rankTooltipValues(values, 10).hidden).toBe(0)
  })
})
