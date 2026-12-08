import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { DriverSeasonResult } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import DriverResultsTable from './DriverResultsTable'

const SEASON = 2031

function result(overrides: Partial<DriverSeasonResult> = {}): DriverSeasonResult {
  return {
    round: 1,
    race_name: 'First Grand Prix',
    qualifying_position: 3,
    grid: 3,
    position: 1,
    position_text: '1',
    points: 25,
    sprint_points: 8,
    ...overrides,
  }
}

const RESULTS = [
  result(),
  result({
    round: 2,
    race_name: 'Second Grand Prix',
    qualifying_position: 5,
    grid: 6,
    position: null,
    position_text: 'R',
    points: 0,
    sprint_points: null,
  }),
  result({
    round: 3,
    race_name: 'Third Grand Prix',
    grid: null,
    position: null,
    position_text: null,
    points: 0.5,
    sprint_points: null,
  }),
  result({ round: 4, race_name: 'Fourth Grand Prix', qualifying_position: null, points: 10 }),
]

function renderTable(results: DriverSeasonResult[]) {
  renderWithProviders(<DriverResultsTable results={results} season={SEASON} />, {})
}

function cellTexts(row: HTMLElement) {
  return within(row)
    .getAllByRole('cell')
    .map((cell) => cell.textContent?.trim())
}

describe('DriverResultsTable', () => {
  it('shows a row for each round with qualifying, grid, finish and points', () => {
    renderTable(RESULTS)

    const rows = screen.getAllByRole('row').slice(1, -1)
    expect(cellTexts(rows[0])).toEqual(['1', 'First Grand Prix', 'P3', '3', 'P1', '25', '8'])
  })

  it('shows a DNF and a missing sprint', () => {
    renderTable(RESULTS)

    const rows = screen.getAllByRole('row').slice(1, -1)
    expect(cellTexts(rows[1])).toEqual(['2', 'Second Grand Prix', 'P5', '6', 'DNF', '0', '-'])
  })

  it('shows dashes for a qualifying-only round', () => {
    renderTable(RESULTS)

    const rows = screen.getAllByRole('row').slice(1, -1)
    expect(cellTexts(rows[2])).toEqual(['3', 'Third Grand Prix', 'P3', '-', '-', '0.5', '-'])
    expect(cellTexts(rows[3])[2]).toBe('-')
  })

  it('totals race points and sprint points', () => {
    renderTable(RESULTS)

    const footer = screen.getAllByRole('row').at(-1) as HTMLElement
    expect(within(footer).getByRole('rowheader', { name: 'Total' })).toBeVisible()
    expect(within(footer).getByRole('cell')).toHaveTextContent('51.5')
  })

  it('links each race name to the race page', () => {
    renderTable(RESULTS)

    expect(screen.getByRole('link', { name: 'First Grand Prix' })).toHaveAttribute(
      'href',
      `/races/${SEASON}/1`,
    )
    expect(screen.getByRole('link', { name: 'Fourth Grand Prix' })).toHaveAttribute(
      'href',
      `/races/${SEASON}/4`,
    )
  })

  it('shows a zero total when there are no results', () => {
    renderTable([])

    const footer = screen.getAllByRole('row').at(-1) as HTMLElement
    expect(within(footer).getByRole('cell')).toHaveTextContent('0')
  })
})
