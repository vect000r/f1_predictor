import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import ChartTooltip from './ChartTooltip'

const VALUES = Array.from({ length: 12 }, (_, index) => ({ id: `d${index}`, points: index }))
const NAMES = Object.fromEntries(VALUES.map(({ id }) => [id, `Driver ${id}`]))

describe('ChartTooltip', () => {
  it('titles the round and lists the ten highest scores first', () => {
    render(
      <ChartTooltip active values={VALUES} round={3} raceName="Third Grand Prix" names={NAMES} />,
    )

    expect(screen.getByText('Round 3 · Third Grand Prix')).toBeVisible()
    const rows = screen.getAllByRole('listitem').map((row) => row.textContent)
    expect(rows).toHaveLength(10)
    expect(rows[0]).toBe('Driver d1111')
    expect(rows[9]).toBe('Driver d22')
    expect(screen.getByText('+2 more')).toBeVisible()
  })

  it('shows no overflow note when everyone fits', () => {
    render(<ChartTooltip active values={VALUES.slice(0, 3)} round={1} names={NAMES} />)

    expect(screen.getByText('Round 1')).toBeVisible()
    expect(screen.queryByText(/more$/)).not.toBeInTheDocument()
  })

  it('lets long names shrink to fit narrow screens', () => {
    render(<ChartTooltip active values={VALUES} round={1} names={NAMES} />)

    expect(screen.getByRole('list')).toHaveClass('auto-cols-[minmax(0,1fr)]')
    for (const row of screen.getAllByRole('listitem')) {
      expect(row).toHaveClass('min-w-0')
      expect(row.firstElementChild).toHaveClass('min-w-0', 'truncate')
    }
  })

  it('formats the values with the given function', () => {
    render(
      <ChartTooltip
        active
        values={[{ id: 'd1', points: 0.25 }]}
        round={1}
        names={NAMES}
        format={(value) => `${value * 100}%`}
      />,
    )

    expect(screen.getByText('25%')).toBeVisible()
  })

  it('renders nothing while inactive', () => {
    const { container } = render(<ChartTooltip values={VALUES} round={1} names={NAMES} />)

    expect(container).toBeEmptyDOMElement()
  })
})
