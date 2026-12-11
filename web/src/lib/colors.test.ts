import { describe, expect, it } from 'vitest'
import { chartLineStyle } from './colors'

describe('chartLineStyle', () => {
  it('gives the four leading lines their own style and the rest thin silver', () => {
    expect([0, 1, 2, 3].map((rank) => chartLineStyle(rank).color)).toEqual([
      'var(--color-pennred)',
      'var(--color-jet)',
      'var(--color-jasper)',
      'var(--color-jet)',
    ])
    expect(chartLineStyle(3).dashArray).toBe('6 4')
    expect(chartLineStyle(4)).toEqual({
      color: 'var(--color-silver)',
      width: 1,
      dashArray: undefined,
    })
  })
})
