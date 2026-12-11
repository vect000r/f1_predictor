import { describe, expect, it } from 'vitest'
import type { ChampionshipPredictionEntry, RacePredictionEntry } from '../api/types'
import { MODEL_RACE } from '../test/predictions'
import {
  formatDelta,
  formatProbability,
  toGridRows,
  toProbabilityEntries,
  toProjectionRows,
} from './predictionViz'

function driver(id: string) {
  return { id, code: null, given_name: 'Given', family_name: id }
}

function raceEntry(id: string, predicted: number, actual: number | null): RacePredictionEntry {
  return {
    predicted_position: predicted,
    actual_position: actual,
    driver: driver(id),
    constructor: null,
  }
}

function titleEntry(
  id: string,
  position: number,
  current: number,
  projected: number,
): ChampionshipPredictionEntry {
  return {
    projected_position: position,
    current_points: current,
    projected_points: projected,
    points_per_race: 1,
    driver: driver(id),
  }
}

describe('toGridRows', () => {
  it('sorts by predicted position and places each driver in the actual order', () => {
    const rows = toGridRows([raceEntry('b', 2, 1), raceEntry('c', 3, 8), raceEntry('a', 1, 2)])

    expect(rows.map((row) => row.entry.driver.id)).toEqual(['a', 'b', 'c'])
    expect(rows.map((row) => row.actualIndex)).toEqual([1, 0, 2])
    expect(rows.map((row) => row.delta)).toEqual([1, -1, 5])
  })

  it('flags exact hits and misses of five places or more', () => {
    const rows = toGridRows([
      raceEntry('a', 1, 1),
      raceEntry('b', 2, 6),
      raceEntry('c', 3, 7),
      raceEntry('d', 9, 4),
    ])

    expect(rows.map((row) => row.isExact)).toEqual([true, false, false, false])
    expect(rows.map((row) => row.isBigMiss)).toEqual([false, false, false, true])
  })

  it('puts drivers without an actual position last, in predicted order', () => {
    const rows = toGridRows([
      raceEntry('a', 1, null),
      raceEntry('b', 2, null),
      raceEntry('c', 3, 1),
    ])

    expect(rows.map((row) => row.actualIndex)).toEqual([1, 2, 0])
    expect(rows[0]).toMatchObject({ delta: null, isExact: false, isBigMiss: false })
  })

  it('keeps the predicted order for tied actual positions', () => {
    const rows = toGridRows([raceEntry('b', 2, 3), raceEntry('a', 1, 3)])

    expect(rows.map((row) => row.actualIndex)).toEqual([0, 1])
  })

  it('returns nothing for no entries', () => {
    expect(toGridRows([])).toEqual([])
  })
})

describe('formatDelta', () => {
  it.each([
    [3, '+3'],
    [-2, '−2'],
    [0, '='],
    [null, '-'],
  ])('formats %s as %s', (delta, text) => {
    expect(formatDelta(delta)).toBe(text)
  })
})

describe('toProjectionRows', () => {
  it('sorts by projected position and scales to the highest points', () => {
    const rows = toProjectionRows([titleEntry('b', 2, 50, 100), titleEntry('a', 1, 100, 200)])

    expect(rows.map((row) => row.entry.driver.id)).toEqual(['a', 'b'])
    expect(rows.map((row) => [row.currentShare, row.projectedShare])).toEqual([
      [0.5, 1],
      [0.25, 0.5],
    ])
  })

  it('orders tied positions by projected points', () => {
    const rows = toProjectionRows([titleEntry('b', 1, 0, 10), titleEntry('a', 1, 0, 20)])

    expect(rows.map((row) => row.entry.driver.id)).toEqual(['a', 'b'])
  })

  it('draws empty bars when nobody has points', () => {
    expect(toProjectionRows([titleEntry('a', 1, 0, 0)])[0]).toMatchObject({
      currentShare: 0,
      projectedShare: 0,
    })
  })

  it('returns nothing for no entries', () => {
    expect(toProjectionRows([])).toEqual([])
  })
})

describe('probabilities', () => {
  it.each([
    [0, '<1%'],
    [0.009, '<1%'],
    [0.01, '1%'],
    [0.344, '34%'],
    [1, '100%'],
  ])('formats %s as %s', (value, text) => {
    expect(formatProbability(value)).toBe(text)
  })

  it('are used only with a model basis and complete numbers', () => {
    const { entries } = MODEL_RACE
    const incomplete = [{ ...entries[0], p_win: null }, entries[1]]

    expect(toProbabilityEntries(MODEL_RACE)).toHaveLength(2)
    expect(toProbabilityEntries({ basis: 'form', entries })).toEqual([])
    expect(toProbabilityEntries({ basis: 'model_pre_qualifying', entries: incomplete })).toEqual([])
  })
})
