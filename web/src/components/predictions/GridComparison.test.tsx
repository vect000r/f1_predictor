import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { RacePredictionEntry } from '../../api/types'
import GridComparison from './GridComparison'

function entry(family: string, predicted: number, actual: number | null): RacePredictionEntry {
  return {
    predicted_position: predicted,
    actual_position: actual,
    driver: { id: family, code: null, given_name: 'Given', family_name: family },
    constructor: { id: 'team_one', name: 'Team One' },
  }
}

const COMPLETED = [entry('Alpha', 1, 1), entry('Beta', 2, 8), entry('Gamma', 3, 2)]

function bodyRows() {
  return within(screen.getByRole('table', { name: 'Predicted race order' }))
    .getAllByRole('row')
    .slice(1)
    .map((row) =>
      within(row)
        .getAllByRole('cell')
        .map((cell) => cell.textContent),
    )
}

describe('GridComparison', () => {
  it('links each driver across the columns and marks big misses in red', () => {
    render(<GridComparison entries={COMPLETED} completed />)

    const lines = screen.getByTestId('connectors').querySelectorAll('line')

    expect([...lines].map((line) => line.getAttribute('stroke'))).toEqual([
      'var(--color-jet)',
      'var(--color-pennred)',
      'var(--color-jet)',
    ])
    expect(lines[1].getAttribute('y1')).not.toBe(lines[1].getAttribute('y2'))
    expect(lines[0].getAttribute('y1')).toBe(lines[0].getAttribute('y2'))
  })

  it('draws no connector for a driver without a result', () => {
    render(<GridComparison entries={[entry('Alpha', 1, 1), entry('Beta', 2, null)]} completed />)

    expect(screen.getByTestId('connectors').querySelectorAll('line')).toHaveLength(1)
  })

  it('gives the same data in a table, with exact hits marked', () => {
    render(<GridComparison entries={COMPLETED} completed />)

    expect(bodyRows()).toEqual([
      ['1', 'Given AlphaTeam One', '1', '='],
      ['2', 'Given BetaTeam One', '8', '+6'],
      ['3', 'Given GammaTeam One', '2', '−1'],
    ])
    const table = screen.getByRole('table')
    expect(within(table).getByText('=')).toHaveClass('text-pennred', 'font-semibold')
  })

  it('hides the diagram from screen readers', () => {
    render(<GridComparison entries={COMPLETED} completed />)

    expect(screen.getByTestId('connectors').closest('[aria-hidden="true"]')).not.toBeNull()
    expect(screen.getByRole('table').closest('[aria-hidden="true"]')).toBeNull()
  })

  it('shows only the prediction for an upcoming race', () => {
    render(<GridComparison entries={[entry('Alpha', 1, null)]} completed={false} />)

    expect(screen.getByText('Result after the race')).toBeInTheDocument()
    expect(screen.queryByTestId('connectors')).toBeNull()
    expect(bodyRows()).toEqual([['1', 'Given AlphaTeam One']])
  })

  it('renders nothing without entries', () => {
    const { container } = render(<GridComparison entries={[]} completed />)

    expect(container).toBeEmptyDOMElement()
  })
})
