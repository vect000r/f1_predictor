import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { cloneElement } from 'react'
import { describe, expect, it, vi } from 'vitest'
import type { ChampionshipHistoryResponse } from '../../api/types'
import { ADA, BO, MODEL_CHAMPIONSHIP } from '../../test/predictions'
import { renderWithProviders } from '../../test/render'
import TitleOddsChart from './TitleOddsChart'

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

const HISTORY_URL = '/api/predictions/championship/history?season=2031'
const CHAMPIONSHIP_URL = '/api/predictions/championship?season=2031'

const HISTORY: ChampionshipHistoryResponse = {
  season: 2031,
  state: 'available',
  unavailable_reason: null,
  rounds: [
    {
      after_round: 1,
      drivers: [
        { driver_id: ADA.id, p_title: 0.3 },
        { driver_id: BO.id, p_title: 0.5 },
      ],
      constructors: [{ constructor_id: 'red', p_title: 0.8 }],
    },
    {
      after_round: 2,
      drivers: [
        { driver_id: ADA.id, p_title: 0.6 },
        { driver_id: BO.id, p_title: 0.004 },
      ],
      constructors: [{ constructor_id: 'red', p_title: 0.9 }],
    },
  ],
}

const CHAMPIONSHIP = {
  ...MODEL_CHAMPIONSHIP,
  entries: [ADA, BO].map((driver, index) => ({
    projected_position: index + 1,
    driver,
    current_points: 10,
    projected_points: 100,
    points_per_race: 5,
  })),
  constructors: [
    {
      constructor: { id: 'red', name: 'Red Team' },
      current_points: 20,
      expected_points: 200,
      p_title: 0.9,
      points_p10: 150,
      points_p90: 250,
    },
  ],
}

function renderChart(history: unknown = HISTORY, championship: unknown = CHAMPIONSHIP) {
  return renderWithProviders(<TitleOddsChart season={2031} />, {
    responses: { [HISTORY_URL]: history, [CHAMPIONSHIP_URL]: championship },
  })
}

describe('TitleOddsChart', () => {
  it('draws the driver chart with a caption, a legend in order of latest odds and a table', async () => {
    renderChart()

    expect(
      await screen.findByRole('img', { name: 'Driver title probability by round' }),
    ).toBeVisible()
    expect(screen.getByText(/title probability after each round/)).toBeVisible()
    const legend = screen.getByRole('list', { name: 'Chart legend' })
    expect(within(legend).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'ADA',
      'BOB',
    ])
    const table = screen.getByRole('table', { name: 'Driver title probability by round' })
    expect(within(table).getAllByRole('row').map((row) => row.textContent)).toEqual([
      'RoundAda AlderBo Birch',
      '130%50%',
      '260%<1%',
    ])
  })

  it('switches to constructors', async () => {
    renderChart()
    await screen.findByRole('img', { name: 'Driver title probability by round' })

    await userEvent.click(screen.getByRole('button', { name: 'Constructors' }))

    expect(screen.getByRole('img', { name: 'Constructor title probability by round' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Constructors' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(screen.getByRole('button', { name: 'Drivers' })).toHaveAttribute('aria-pressed', 'false')
    const legend = screen.getByRole('list', { name: 'Chart legend' })
    expect(within(legend).getByText('Red Team')).toBeVisible()
  })

  it('offers no constructor toggle without constructor odds', async () => {
    const rounds = HISTORY.rounds.map((round) => ({ ...round, constructors: [] }))
    renderChart({ ...HISTORY, rounds })
    await screen.findByRole('img', { name: 'Driver title probability by round' })

    expect(screen.queryByRole('button', { name: 'Constructors' })).not.toBeInTheDocument()
  })

  it('falls back to the id when names are unknown', async () => {
    renderChart(HISTORY, { ...CHAMPIONSHIP, entries: [] })

    const table = await screen.findByRole('table', { name: 'Driver title probability by round' })

    expect(within(table).getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual([
      'Round',
      ADA.id,
      BO.id,
    ])
  })

  it.each([
    ['the model is not available', { ...HISTORY, state: 'unavailable', rounds: [] }],
    ['there are no rounds', { ...HISTORY, rounds: [] }],
    ['no round has probabilities', { ...HISTORY, rounds: [{ after_round: 1, drivers: [], constructors: [] }] }],
  ])('renders nothing when %s', async (_name, history) => {
    const { container } = renderChart(history)

    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))

    expect(container).toBeEmptyDOMElement()
  })

  it('renders nothing when the request fails', async () => {
    const { container } = renderWithProviders(<TitleOddsChart season={2031} />)

    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))

    expect(container).toBeEmptyDOMElement()
  })
})
