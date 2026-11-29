import { describe, expect, it } from 'vitest'
import {
  formatDate,
  formatDateTime,
  formatPoints,
  formatPosition,
  formatRelative,
} from './format'

const NOW = new Date('2031-06-15T12:00:00Z')
const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

function relative(offsetMs: number): string {
  return formatRelative(new Date(NOW.getTime() + offsetMs).toISOString(), NOW, 'en-US')
}

describe('formatPoints', () => {
  it.each([
    [25, '25'],
    [12.5, '12.5'],
    [0, '0'],
    [0.5, '0.5'],
    [37.00000001, '37'],
  ])('formats %d as %s', (points, expected) => {
    expect(formatPoints(points)).toBe(expected)
  })
})

describe('formatPosition', () => {
  it.each([
    [1, '1', 'P1'],
    [18, 'R', 'DNF'],
    [null, 'D', 'DSQ'],
    [null, 'W', 'DNS'],
    [null, 'N', 'NC'],
    [3, '3', 'P3'],
    [15, 'E', 'EXC'],
    [20, 'F', 'DNQ'],
    [7, 'X', 'X'],
    [1, 'constructor', 'constructor'],
    [null, '5', '5'],
    [null, '-', '-'],
    [null, null, '-'],
    [7, null, 'P7'],
  ])('formats position %s with text %s as %s', (position, positionText, expected) => {
    expect(formatPosition(position, positionText)).toBe(expected)
  })
})

describe('date helpers', () => {
  it('formats a date and time in the given time zone', () => {
    const options = { locale: 'en-GB', timeZone: 'Asia/Tokyo' }

    expect(formatDateTime('2031-03-15T05:00:00Z', options)).toBe('15 Mar 2031, 14:00')
  })

  it('formats a timestamp as a date in the given time zone', () => {
    const options = { locale: 'en-GB', timeZone: 'Pacific/Auckland' }

    expect(formatDate('2031-03-15T20:00:00Z', options)).toBe('16 Mar 2031')
  })

  it('keeps a date-only value on the same day in any time zone', () => {
    const options = { locale: 'en-GB', timeZone: 'America/Los_Angeles' }

    expect(formatDate('2031-03-15', options)).toBe('15 Mar 2031')
  })
})

describe('formatRelative', () => {
  it.each([
    [0, 'now'],
    [30 * 1000, 'in 30 seconds'],
    [-5 * MINUTE, '5 minutes ago'],
    [3 * HOUR, 'in 3 hours'],
    [-36 * HOUR, 'yesterday'],
    [2 * DAY + 5 * HOUR, 'in 2 days'],
    [14 * DAY, 'in 2 weeks'],
    [-90 * DAY, '3 months ago'],
    [400 * DAY, 'next year'],
  ])('describes an offset of %d ms as %s', (offset, expected) => {
    expect(relative(offset)).toBe(expected)
  })
})
