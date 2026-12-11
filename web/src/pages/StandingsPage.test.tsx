import { screen, within } from '@testing-library/react'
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

vi.mock('../components/standings/TitleOddsChart', () => ({
  default: ({ season }: { season: number }) => <div>Title chances chart {season}</div>,
}))

const IN_SEASON = {
  '/api/status': status(),
  '/api/seasons/2031/standings/drivers': DRIVER_STANDINGS,
  '/api/seasons/2031/standings/constructors': CONSTRUCTOR_STANDINGS,
}

describe('StandingsPage', () => {
  it('shows both tables for the status season', async () => {
    renderPage('/standings', IN_SEASON)

    expect(await screen.findByText('After round 4')).toBeVisible()
    const drivers = screen.getByRole('table', { name: 'Driver standings' })
    const row = within(drivers).getByRole('row', { name: /Given Family/ })
    expect(row).toHaveTextContent('Team One')
    expect(row).toHaveTextContent('12.5')
    expect(row.querySelectorAll('td')[3]).toHaveTextContent('2')
    const constructors = screen.getByRole('table', { name: 'Constructor standings' })
    expect(within(constructors).getByRole('row', { name: /Team One/ })).toHaveTextContent('30')
    expect(screen.getByText('Points chart')).toBeVisible()
  })

  it('puts the points chart above the tables', async () => {
    renderPage('/standings', IN_SEASON)
    await screen.findByText('After round 4')

    const chart = screen.getByText('Points chart')
    const [firstTable] = screen.getAllByRole('table')

    expect(chart.compareDocumentPosition(firstTable)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  })

  it('places the title chances chart between the points chart and the tables', async () => {
    renderPage('/standings', IN_SEASON)
    await screen.findByText('After round 4')

    const points = screen.getByText('Points chart')
    const title = screen.getByText('Title chances chart 2031')
    const [firstTable] = screen.getAllByRole('table')

    expect(points.compareDocumentPosition(title)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    expect(title.compareDocumentPosition(firstTable)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  })

  it('uses the season from the URL and records a change of season', async () => {
    renderPage('/standings', IN_SEASON)
    await screen.findByText('After round 4')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Season' }), '2030')

    expect(screen.getByLabelText('location')).toHaveTextContent('season=2030')
  })

  it('labels the status season as final standings in the off-season only', async () => {
    const responses = {
      ...IN_SEASON,
      '/api/status': status({ phase: 'off_season' }),
      '/api/seasons/2030/standings/drivers': { ...DRIVER_STANDINGS, season: 2030, round: 22 },
      '/api/seasons/2030/standings/constructors': {
        ...CONSTRUCTOR_STANDINGS,
        season: 2030,
        round: 22,
      },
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

    const tables = screen.getAllByRole('table')

    expect(tables).toHaveLength(2)
    tables.forEach((table) => expect(table.closest('.overflow-x-auto')).not.toBeNull())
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
