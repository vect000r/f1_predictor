import { describe, expect, it } from 'vitest'
import type { TitleOddsRound } from '../api/types'
import { hasTitleOdds, rankByLatestOdds, toTitleRows } from './titleOdds'

const ROUNDS: TitleOddsRound[] = [
  {
    after_round: 1,
    drivers: [
      { driver_id: 'a', p_title: 0.6 },
      { driver_id: 'b', p_title: 0.3 },
    ],
    constructors: [{ constructor_id: 'x', p_title: 0.7 }],
  },
  {
    after_round: 2,
    drivers: [
      { driver_id: 'a', p_title: 0.2 },
      { driver_id: 'b', p_title: 0.5 },
      { driver_id: 'c', p_title: 0.5 },
    ],
    constructors: [{ constructor_id: 'x', p_title: 0.4 }],
  },
]

describe('rankByLatestOdds', () => {
  it('orders by the latest probability and breaks ties by id', () => {
    expect(rankByLatestOdds(ROUNDS, 'drivers')).toEqual(['b', 'c', 'a'])
  })

  it('ranks constructors separately', () => {
    expect(rankByLatestOdds(ROUNDS, 'constructors')).toEqual(['x'])
  })

  it('keeps a driver that left the model in the ranking by its last value', () => {
    const rounds = [ROUNDS[0], { ...ROUNDS[1], drivers: [{ driver_id: 'b', p_title: 0.9 }] }]

    expect(rankByLatestOdds(rounds, 'drivers')).toEqual(['b', 'a'])
  })
})

describe('toTitleRows', () => {
  it('makes one row per round with null for a missing driver', () => {
    expect(toTitleRows(ROUNDS, 'drivers', ['a', 'c'])).toEqual([
      { round: 1, a: 0.6, c: null },
      { round: 2, a: 0.2, c: 0.5 },
    ])
  })
})

describe('hasTitleOdds', () => {
  it('is false without any probabilities', () => {
    expect(hasTitleOdds([], 'drivers')).toBe(false)
    expect(hasTitleOdds([{ after_round: 1, drivers: [], constructors: [] }], 'drivers')).toBe(false)
  })

  it('is true when a round has probabilities for the kind', () => {
    expect(hasTitleOdds(ROUNDS, 'constructors')).toBe(true)
  })
})
