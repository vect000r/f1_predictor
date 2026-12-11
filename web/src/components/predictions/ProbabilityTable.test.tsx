import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { toProbabilityEntries } from '../../lib/predictionViz'
import { MODEL_RACE } from '../../test/predictions'
import ProbabilityTable from './ProbabilityTable'

const ENTRIES = toProbabilityEntries(MODEL_RACE)

function drivers() {
  return screen.getAllByRole('rowheader').map((cell) => cell.textContent?.match(/Alder|Birch/)?.[0])
}

describe('ProbabilityTable', () => {
  it('shows each chance as text beside a decorative bar', () => {
    render(<ProbabilityTable entries={ENTRIES} />)

    const [, first, second] = within(screen.getByRole('table')).getAllByRole('row')
    expect(first).toHaveTextContent('34%70%90%8%3.2')
    expect(second).toHaveTextContent('<1%80%85%10%4.6')
    const bar = first.querySelector<HTMLElement>('[data-bar="probability"]')
    expect(bar?.style.width).toBe('34%')
    expect(bar?.parentElement).toHaveAttribute('aria-hidden', 'true')
  })

  it('tags only the drivers with little data', () => {
    render(<ProbabilityTable entries={ENTRIES} />)

    expect(screen.getByRole('rowheader', { name: /Birch/ })).toHaveTextContent('low data')
    expect(screen.getByRole('rowheader', { name: /Alder/ })).not.toHaveTextContent('low data')
  })

  it('sorts by expected position, win or podium', async () => {
    render(<ProbabilityTable entries={ENTRIES} />)
    expect(drivers()).toEqual(['Alder', 'Birch'])

    await userEvent.click(screen.getByRole('button', { name: 'Podium' }))
    expect(drivers()).toEqual(['Birch', 'Alder'])
    expect(screen.getByRole('button', { name: 'Podium' })).toHaveAttribute('aria-pressed', 'true')

    await userEvent.click(screen.getByRole('button', { name: 'Win' }))
    expect(drivers()).toEqual(['Alder', 'Birch'])
  })

  it('keeps the other figures in an expandable row on small screens', async () => {
    render(<ProbabilityTable entries={ENTRIES} />)
    expect(screen.getByRole('columnheader', { name: 'DNF' })).toHaveClass('hidden', 'md:table-cell')
    expect(screen.queryByText(/Expected position 3\.2/)).toBeNull()

    const toggle = screen.getByRole('button', { name: 'More for Alder' })
    await userEvent.click(toggle)

    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByText(/Expected position 3\.2/).closest('tr')).toHaveClass('md:hidden')
  })
})
