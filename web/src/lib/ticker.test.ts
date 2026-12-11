import { describe, expect, it } from 'vitest'
import type { RaceDetail } from '../api/types'
import { tickerItems } from './ticker'

function rows(...names: string[]) {
  return names.map((family, index) => ({
    position: index + 1,
    driver: { id: family, code: null, given_name: 'Test', family_name: family },
  }))
}

function race(round: number, results: object): RaceDetail {
  return { round, results: { race: [], qualifying: [], sprint: [], ...results } } as unknown as RaceDetail
}

describe('tickerItems', () => {
  it('lists winner and pole, newest round first', () => {
    const items = tickerItems([
      race(1, { race: rows('Early') }),
      race(2, { race: rows('Winner', 'Second'), qualifying: rows('Quick') }),
    ])

    expect(items.map(({ round, text }) => [round, text])).toEqual([
      [2, 'Race won by Test Winner'],
      [2, 'Pole: Test Quick'],
      [1, 'Race won by Test Early'],
    ])
  })

  it('adds the sprint winner when there was a sprint', () => {
    const items = tickerItems([race(3, { race: rows('Main'), sprint: rows('Short') })])

    expect(items.map((item) => item.text)).toEqual([
      'Race won by Test Main',
      'Sprint won by Test Short',
    ])
  })

  it('is empty without races or results', () => {
    expect(tickerItems([])).toEqual([])
    expect(tickerItems([race(1, {})])).toEqual([])
  })
})
