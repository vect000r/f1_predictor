import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../test/render'
import HomePage from './HomePage'

const STATUS = {
  phase: 'in_season',
  season: 2031,
  standings_season: 2031,
  latest_completed_round: 4,
  next_event: null,
  last_sync_at: null,
  last_sync_status: null,
}

const NAMES = ['One', 'Two', 'Three', 'Four', 'Five', 'Six']

const DRIVER_STANDINGS = {
  season: 2031,
  round: 4,
  standings: NAMES.map((family, index) => ({
    position: index + 1,
    driver: { id: family, code: null, given_name: 'Test', family_name: family },
    constructor: null,
    points: 100 - index,
    wins: 0,
  })),
}

const CONSTRUCTOR_STANDINGS = {
  season: 2031,
  round: 4,
  standings: NAMES.map((name, index) => ({
    position: index + 1,
    constructor: { id: name, name: `Team ${name}` },
    points: 200 - index,
    wins: 0,
  })),
}

const BACKTEST = {
  races: 5,
  mean_abs_position_error: 2.34,
  spearman_mean: null,
  winner_hit_rate: 0.6,
  podium_overlap: 0.5,
}

function renderHome(backtest: typeof BACKTEST | null) {
  return renderWithProviders(<HomePage />, {
    responses: {
      '/api/status': STATUS,
      '/api/seasons/2031/standings/drivers': DRIVER_STANDINGS,
      '/api/seasons/2031/standings/constructors': CONSTRUCTOR_STANDINGS,
      '/api/predictions/race': { state: 'upcoming', backtest },
    },
  })
}

describe('HomePage', () => {
  it('shows the hero headline and the leader block', async () => {
    renderHome(BACKTEST)

    expect(
      await screen.findByRole('heading', { level: 1, name: 'One leads by 1 point.' }),
    ).toBeVisible()
    expect(screen.getByRole('region', { name: 'Championship leader' })).toHaveTextContent('P1')
  })

  it('shows the top five drivers and constructors with links', async () => {
    renderHome(BACKTEST)

    const drivers = within(await screen.findByRole('region', { name: 'Drivers standings' }))
    const teams = within(screen.getByRole('region', { name: 'Constructors standings' }))

    expect(await drivers.findAllByRole('listitem')).toHaveLength(5)
    expect(await teams.findAllByRole('listitem')).toHaveLength(5)
    expect(drivers.getByRole('link', { name: /Test One/ })).toHaveAttribute('href', '/drivers/One')
    expect(teams.getByRole('link', { name: /Team One/ })).toHaveAttribute('href', '/standings')
    expect(drivers.getByRole('link', { name: 'Full standings' })).toHaveAttribute(
      'href',
      '/standings',
    )
  })

  it('shows the accuracy pull quote as a third column', async () => {
    renderHome(BACKTEST)

    const column = within(await screen.findByRole('region', { name: 'How we did' }))

    expect(column.getByRole('blockquote')).toHaveTextContent('60%')
    expect(column.getByRole('blockquote')).toHaveTextContent('2.3 positions')
    expect(column.getByRole('link', { name: 'All predictions' })).toHaveAttribute(
      'href',
      '/predictions',
    )
  })

  it('hides the quote without a backtest', async () => {
    renderHome(null)

    const drivers = within(await screen.findByRole('region', { name: 'Drivers standings' }))
    await drivers.findAllByRole('listitem')

    expect(screen.queryByRole('region', { name: 'How we did' })).not.toBeInTheDocument()
    expect(screen.queryByRole('blockquote')).not.toBeInTheDocument()
  })

  it('keeps the page when the status fails to load', async () => {
    renderWithProviders(<HomePage />, {
      responses: { '/api/status': { status: 422, body: { detail: [] } } },
    })

    expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0)
    expect(await screen.findByRole('heading', { level: 1 })).toBeVisible()
  })
})
