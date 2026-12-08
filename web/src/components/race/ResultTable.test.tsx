import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ResultRow } from '../../api/types'
import ResultTable from './ResultTable'

function row(overrides: Partial<Omit<ResultRow, 'constructor'>> = {}): ResultRow {
  return {
    position: 1,
    position_text: '1',
    driver: { id: 'one', code: 'ONE', given_name: 'Ada', family_name: 'Alpha' },
    constructor: { id: 'team_one', name: 'Team One' },
    car_number: 7,
    grid: 3,
    points: 25,
    status: 'Finished',
    laps: 50,
    source: 'jolpica',
    ...overrides,
  }
}

function cells(index: number): (string | undefined)[] {
  const dataRow = screen.getAllByRole('row')[index]
  return within(dataRow)
    .getAllByRole('cell')
    .map((cell) => cell.textContent?.trim())
}

describe('ResultTable', () => {
  it('shows one row per driver with the gained positions', () => {
    render(<ResultTable label="Race" rows={[row()]} />)

    expect(cells(1)).toEqual(['P1', 'AAAda AlphaONE', 'Team One', '3', '+2', '25', 'Finished'])
  })

  it('shows lost positions with a minus and leaves a pit-lane start blank', () => {
    const lost = row({
      position: 5,
      position_text: '5',
      grid: 2,
      driver: { ...row().driver, id: 'b' },
    })
    const pitLane = row({
      grid: 0,
      position: 4,
      position_text: '4',
      driver: { ...row().driver, id: 'c' },
    })
    render(<ResultTable label="Race" rows={[lost, pitLane]} />)

    expect(cells(1)[4]).toBe('-3')
    expect(cells(2)[4]).toBe('')
  })

  it('labels a retirement as DNF and leaves the gain blank', () => {
    render(<ResultTable label="Race" rows={[row({ position: null, position_text: 'R' })]} />)

    expect(cells(1)[0]).toBe('DNF')
    expect(cells(1)[4]).toBe('')
  })

  it('marks OpenF1 rows as provisional only', () => {
    const official = row({ driver: { ...row().driver, id: 'b' } })
    render(<ResultTable label="Race" rows={[row({ source: 'openf1' }), official]} />)

    const badges = screen.getAllByText('Provisional')

    expect(badges).toHaveLength(1)
    expect(badges[0]).toHaveAttribute(
      'title',
      'Provisional data from OpenF1; official results follow',
    )
  })
})
