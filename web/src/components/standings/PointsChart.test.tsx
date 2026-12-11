import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { cloneElement } from 'react'
import { describe, expect, it, vi } from 'vitest'
import type { DriverHistory } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import PointsChart from './PointsChart'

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

const HISTORY_URL = '/api/seasons/2031/standings/drivers/history'
const DRIVER_COUNT = 12

function history(index: number): DriverHistory {
  return {
    driver: { id: `d${index}`, code: `D${index}`, given_name: 'Given', family_name: `F${index}` },
    points: [index, index * 2],
  }
}

const DRIVERS = Array.from({ length: DRIVER_COUNT }, (_, index) => history(index + 1))
const RESPONSE = {
  season: 2031,
  rounds: [
    { round: 1, race_name: 'One' },
    { round: 2, race_name: 'Two' },
  ],
  drivers: DRIVERS,
}

function renderChart(response: unknown = RESPONSE) {
  return renderWithProviders(<PointsChart season={2031} />, {
    responses: { [HISTORY_URL]: response },
  })
}

function legendCodes(): string[] {
  return screen.getAllByText(/^D\d+$/).map((item) => item.textContent ?? '')
}

describe('PointsChart', () => {
  it('shows the ten leading drivers by default and all of them on request', async () => {
    renderChart()

    expect(await screen.findByRole('img', { name: 'Cumulative points by round' })).toBeVisible()
    expect(legendCodes()).toHaveLength(10)
    expect(screen.queryByText('D1')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Show all drivers' }))

    expect(legendCodes()).toHaveLength(DRIVER_COUNT)
    expect(screen.getByText('D1')).toBeVisible()
  })

  it('lists the legend in championship order', async () => {
    renderChart({ ...RESPONSE, drivers: [history(2), history(10), history(1)] })

    await screen.findByRole('img', { name: 'Cumulative points by round' })

    expect(legendCodes()).toEqual(['D10', 'D2', 'D1'])
  })

  it('offers no toggle when there are ten drivers or fewer', async () => {
    renderChart({ ...RESPONSE, drivers: DRIVERS.slice(0, 3) })

    await screen.findByRole('img', { name: 'Cumulative points by round' })

    expect(screen.queryByRole('button', { name: 'Show all drivers' })).not.toBeInTheDocument()
  })

  it('shows an empty message without history', async () => {
    renderChart({ ...RESPONSE, drivers: [] })

    expect(await screen.findByText('No points history yet.')).toBeVisible()
  })
})
