import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { cloneElement } from 'react'
import { render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { pace, stint } from '../../test/pace'
import DegradationChart from './DegradationChart'

vi.mock('recharts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('recharts')>()
  return {
    ...actual,
    ResponsiveContainer: ({
      children,
    }: {
      children: ReactElement<{ width: number; height: number }>
    }) => cloneElement(children, { width: 600, height: 300 }),
  }
})

const DRIVERS = Array.from({ length: 8 }, (_, index) =>
  pace({
    driver: { id: `d${index}`, code: `D${index}`, given_name: 'Given', family_name: `F${index}` },
    long_run_pace_gap_ms: index * 10,
    stints: [stint({ compound: index % 2 === 0 ? 'SOFT' : 'HARD', slope_ms_per_lap: 35 })],
  }),
)

function shown(): string[] {
  return screen
    .getAllByRole('button')
    .filter((button) => button.getAttribute('aria-pressed') === 'true')
    .map((button) => button.textContent ?? '')
}

describe('DegradationChart', () => {
  it('starts with the six fastest long-run drivers selected', () => {
    render(<DegradationChart drivers={DRIVERS} />)

    expect(shown()).toEqual(['D0', 'D1', 'D2', 'D3', 'D4', 'D5'])
    expect(screen.getByRole('img', { name: 'Lap time by tyre age' })).toBeVisible()
  })

  it('stops at six drivers and lets one go to make room', async () => {
    render(<DegradationChart drivers={DRIVERS} />)

    expect(screen.getByRole('button', { name: 'D6' })).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'D0' }))
    await userEvent.click(screen.getByRole('button', { name: 'D6' }))

    expect(shown()).toEqual(['D1', 'D2', 'D3', 'D4', 'D5', 'D6'])
  })

  it('explains degradation and fuel burn and names each compound once', () => {
    render(<DegradationChart drivers={DRIVERS} />)

    expect(screen.getByText(/fuel burn is not separated out/)).toBeVisible()
    const legend = screen.getByRole('list', { name: 'Compound legend' })
    expect(within(legend).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Hard',
      'Soft',
    ])
  })

  it('gives a hidden table with the compound, tyre ages and degradation per stint', () => {
    render(<DegradationChart drivers={DRIVERS} />)

    const table = screen.getByRole('table', { name: 'Lap time by tyre age' })
    const rows = within(table).getAllByRole('row')

    expect(rows).toHaveLength(7)
    expect(rows[1].textContent).toBe('Given F0Soft2 to 90.035')
    expect(table.parentElement).toHaveClass('sr-only')
  })

  it('renders nothing when no driver has a stint', () => {
    const { container } = render(
      <DegradationChart drivers={[pace({ driver: DRIVERS[0].driver, stints: [] })]} />,
    )

    expect(container).toBeEmptyDOMElement()
  })
})
