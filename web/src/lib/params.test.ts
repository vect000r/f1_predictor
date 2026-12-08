import { describe, expect, it } from 'vitest'
import { isPositiveSafeInt, parsePositiveIntParam } from './params'

const TWENTY_DIGITS = '12345678901234567890'

describe('parsePositiveIntParam', () => {
  it('parses a plain positive integer', () => {
    expect(parsePositiveIntParam('3')).toBe(3)
  })

  it.each([
    ['zero', '0'],
    ['negative', '-1'],
    ['decimal', '1.5'],
    ['exponent', '1e3'],
    ['leading space', ' 3'],
    ['empty', ''],
    ['null', null],
    ['undefined', undefined],
    ['unsafe size', TWENTY_DIGITS],
  ])('rejects %s', (_label, value) => {
    expect(parsePositiveIntParam(value)).toBeNull()
  })
})

describe('isPositiveSafeInt', () => {
  it('accepts only positive safe integers', () => {
    expect(isPositiveSafeInt(2031)).toBe(true)
    expect(isPositiveSafeInt(0)).toBe(false)
    expect(isPositiveSafeInt(1.5)).toBe(false)
    expect(isPositiveSafeInt(Number(TWENTY_DIGITS))).toBe(false)
  })
})
