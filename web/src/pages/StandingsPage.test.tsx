import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import type {
  ConstructorStandingsResponse,
  DriverStandingsResponse,
  StatusResponse,
} from '../api/types'
import { renderWithProviders } from '../test/render'
import StandingsPage from './StandingsPage'

const TEAM = { id: 'team_one', name: 'Team One' }
const DRIVER = { id: 'driver_one', code: 'ONE', given_name: 'Given', family_name: 'Family' }

function status(overrides: Partial<StatusResponse> = {}): StatusResponse {
  return {
    phase: 'in_season',
    season: 2031,
    standings_season: 2031,
    latest_completed_round: 4,
    next_event: null,
    last_sync_at: null,
    last_sync_status: null,
    ...overrides,
  }
}

const DRIVER_STANDINGS: DriverStandingsResponse = {
  season: 2031,
  round: 4,
  standings: [{ position: 1, driver: DRIVER, constructor: TEAM, points: 12.5, wins: 2 }],
}

const CONSTRUCTOR_STANDINGS: ConstructorStandingsResponse = {
  season: 2031,
  round: 4,
  standings: [{ position: 1, constructor: TEAM, points: 30, wins: 3 }],
}

const SEASONS = {
  seasons: [
    { year: 2031, rounds: 22, completed_rounds: 4 },
    { year: 2030, rounds: 22, completed_rounds: 22 },
  ],
}

function LocationProbe() {
  return <output aria-label="location">{useLocation().search}</output>
}

function renderPage(route: string, responses: Record<string, unknown>) {
  return renderWithProviders(
    <>
      <StandingsPage />
      <LocationProbe />
    </>,
    {
      route,
      responses: { '/api/seasons': SEASONS, ...responses },
    },
  )
}

vi.mock('../components/standings/PointsChart', () => ({
  default: () => <div>Points chart</div>,
}))

const IN_SEASON = {
  '/api/status': status(),
  '/api/seasons/2031/standings/drivers': DRIVER_STANDINGS,
  '/api/seasons/2031/standings/constructors': CONSTRUCTOR_STANDINGS,
}

describe('StandingsPage', () => {
  it('shows the drivers table for the status season by default', async () => {
    renderPage('/standings', IN_SEASON)

    expect(await screen.findByText('After round 4')).toBeVisible()
    const row = screen.getByRole('row', { name: /Given Family/ })
    expect(row).toHaveTextContent('1')
    expect(row).toHaveTextContent('Team One')
    expect(row).toHaveTextContent('12.5')
    expect(row.querySelectorAll('td')[4]).toHaveTextContent('2')
    expect(screen.getByRole('button', { name: 'Drivers' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('switches to the constructors table and records the view in the URL', async () => {
    renderPage('/standings', IN_SEASON)
    await screen.findByText('After round 4')

    await userEvent.click(screen.getByRole('button', { name: 'Constructors' }))

    expect(await screen.findByRole('row', { name: /Team One/ })).toHaveTextContent('30')
    expect(screen.getByLabelText('location')).toHaveTextContent('view=constructors')
    expect(screen.queryByRole('row', { name: /Given Family/ })).toBeNull()
  })

  it('uses the season from the URL and keeps the view when the season changes', async () => {
    const responses = {
      ...IN_SEASON,
      '/api/seasons/2030/standings/constructors': { ...CONSTRUCTOR_STANDINGS, season: 2030 },
    }
    renderPage('/standings?view=constructors', responses)
    await screen.findByText('After round 4')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Season' }), '2030')

    expect(screen.getByLabelText('location')).toHaveTextContent('season=2030')
    expect(screen.getByLabelText('location')).toHaveTextContent('view=constructors')
  })

  it('labels the status season as final standings in the off-season only', async () => {
    const responses = {
      ...IN_SEASON,
      '/api/status': status({ phase: 'off_season' }),
      '/api/seasons/2030/standings/drivers': { ...DRIVER_STANDINGS, season: 2030, round: 22 },
    }
    const { unmount } = renderPage('/standings', responses)
    expect(await screen.findByText('Final standings')).toBeVisible()
    unmount()

    renderPage('/standings?season=2030', responses)

    expect(await screen.findByText('After round 22')).toBeVisible()
  })

  it('shows the empty state when no season has standings yet', async () => {
    renderPage('/standings', { '/api/status': status({ standings_season: null }) })

    expect(await screen.findByText('Standings appear after the first race.')).toBeVisible()
  })

  it('shows the empty state for a season without standings rows', async () => {
    const responses = {
      '/api/status': status(),
      '/api/seasons/2031/standings/drivers': { season: 2031, round: null, standings: [] },
    }
    renderPage('/standings', responses)

    expect(await screen.findByText('Standings appear after the first race.')).toBeVisible()
  })

  it('shows a message for an unknown season', async () => {
    renderPage('/standings?season=2099', { '/api/status': status() })

    expect(await screen.findByText('Season not found.')).toBeVisible()
  })

  it('wraps each standings table in a horizontally scrollable element', async () => {
    renderPage('/standings', IN_SEASON)
    await screen.findByText('After round 4')

    expect(screen.getByRole('table').closest('.overflow-x-auto')).not.toBeNull()

    await userEvent.click(screen.getByRole('button', { name: 'Constructors' }))
    await screen.findByRole('row', { name: /Team One/ })

    expect(screen.getByRole('table').closest('.overflow-x-auto')).not.toBeNull()
  })

  it('shows the points chart in the drivers view only', async () => {
    renderPage('/standings', IN_SEASON)

    expect(await screen.findByText('Points chart')).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'Constructors' }))

    await screen.findByRole('row', { name: /Team One/ })
    expect(screen.queryByText('Points chart')).not.toBeInTheDocument()
  })

  it('falls back to the status season for an oversized season in the URL', async () => {
    renderPage('/standings?season=12345678901234567890', IN_SEASON)

    expect(await screen.findByText('After round 4')).toBeVisible()
    expect(fetch).not.toHaveBeenCalledWith(
      expect.stringContaining('12345678901234567890'),
      expect.anything(),
    )
  })
})
