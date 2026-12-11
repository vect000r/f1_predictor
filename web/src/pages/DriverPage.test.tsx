import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router'
import type { DriverDetail, StatusResponse } from '../api/types'
import { readableTeamColor, teamColor } from '../lib/teamColors'
import { renderWithProviders } from '../test/render'
import DriverPage from './DriverPage'

const DRIVER_URL = '/api/seasons/2031/drivers/driver_one'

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

function driverDetail(overrides: Partial<DriverDetail> = {}): DriverDetail {
  return {
    season: 2031,
    driver: { id: 'driver_one', code: 'ONE', given_name: 'Given', family_name: 'Family' },
    nationality: 'Testish',
    permanent_number: 7,
    constructors: [
      { id: 'team_one', name: 'Team One' },
      { id: 'team_two', name: 'Team Two' },
    ],
    standing: { position: 2, points: 12.5, wins: 1 },
    results: [],
    ...overrides,
  }
}

function renderDriverPage(route: string, responses: Record<string, unknown> = {}) {
  return renderWithProviders(
    <Routes>
      <Route path="/drivers/:driverId" element={<DriverPage />} />
    </Routes>,
    { route, responses: { '/api/status': status(), ...responses } },
  )
}

function figures() {
  return screen.getAllByRole('definition').map((figure) => figure.textContent)
}

describe('DriverPage', () => {
  it('shows the header with the details, the constructors in order and the standing', async () => {
    renderDriverPage('/drivers/driver_one', { [DRIVER_URL]: driverDetail() })

    expect(await screen.findByRole('heading', { level: 1, name: 'Given Family' })).toBeVisible()
    expect(screen.getByText('ONE')).toBeVisible()
    expect(screen.getByText('7')).toBeVisible()
    expect(screen.getByText('Testish · Team One → Team Two')).toBeVisible()
    expect(figures()).toEqual(['P2', '12.5', '1'])
  })

  it('colours the number for the latest team of the season', async () => {
    const constructors = [
      { id: 'ferrari', name: 'Ferrari' },
      { id: 'mercedes', name: 'Mercedes' },
    ]
    renderDriverPage('/drivers/driver_one', { [DRIVER_URL]: driverDetail({ constructors }) })

    expect(await screen.findByText('7')).toHaveStyle({
      color: readableTeamColor(teamColor('mercedes'), 140),
    })
  })

  it('shows the results table for the season on the page', async () => {
    const results = [
      {
        round: 3,
        race_name: 'Third Grand Prix',
        qualifying_position: 2,
        grid: 2,
        position: 1,
        position_text: '1',
        points: 25,
        sprint_points: null,
      },
    ]
    renderDriverPage('/drivers/driver_one', { [DRIVER_URL]: driverDetail({ results }) })

    expect(await screen.findByRole('link', { name: 'Third Grand Prix' })).toHaveAttribute(
      'href',
      '/races/2031/3',
    )
  })

  it('leaves out missing details and shows that there is no standing yet', async () => {
    const detail = driverDetail({
      driver: { id: 'driver_one', code: null, given_name: 'Given', family_name: 'Family' },
      nationality: null,
      permanent_number: null,
      constructors: [],
      standing: null,
    })
    renderDriverPage('/drivers/driver_one', { [DRIVER_URL]: detail })

    expect(await screen.findByText('No championship standing yet.')).toBeVisible()
    expect(screen.queryByText(/·/)).toBeNull()
    const header = screen.getByRole('heading', { level: 1 }).closest('header')
    expect(header?.querySelectorAll('p')).toHaveLength(0)
  })

  it('shows a dash for a standing without a position', async () => {
    const detail = driverDetail({ standing: { position: null, points: 0, wins: 3 } })
    renderDriverPage('/drivers/driver_one', { [DRIVER_URL]: detail })

    await screen.findByRole('heading', { name: 'Given Family' })
    expect(figures()).toEqual(['-', '0', '3'])
  })

  it('uses the season from the URL', async () => {
    const detail = driverDetail({ season: 2030, nationality: 'Oldish' })
    renderDriverPage('/drivers/driver_one?season=2030', {
      '/api/seasons/2030/drivers/driver_one': detail,
    })

    expect(await screen.findByText(/^Oldish · /)).toBeVisible()
  })

  it('falls back to the status season when there is no standings season', async () => {
    renderDriverPage('/drivers/driver_one', {
      '/api/status': status({ standings_season: null, season: 2031 }),
      [DRIVER_URL]: driverDetail(),
    })

    expect(await screen.findByRole('heading', { name: 'Given Family' })).toBeVisible()
  })

  it.each(['abc', '0', '1e3', '2031.5', '99999999999999999999'])(
    'ignores the invalid season parameter %s',
    async (value) => {
      renderDriverPage(`/drivers/driver_one?season=${value}`, { [DRIVER_URL]: driverDetail() })

      expect(await screen.findByRole('heading', { name: 'Given Family' })).toBeVisible()
    },
  )

  it('shows the not-found message with a link back for a 404', async () => {
    renderDriverPage('/drivers/driver_one')

    expect(await screen.findByRole('heading', { name: 'Driver not found in 2031' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Back to the drivers' })).toHaveAttribute(
      'href',
      '/drivers?season=2031',
    )
  })

  it('treats an invalid driver id as not found without asking for the driver', async () => {
    renderDriverPage('/drivers/BAD', { '/api/seasons/2031/drivers/BAD': driverDetail() })

    expect(await screen.findByRole('heading', { name: 'Driver not found in 2031' })).toBeVisible()
  })

  it('shows the page title while loading and an error for other failures', async () => {
    renderDriverPage('/drivers/driver_one', {
      [DRIVER_URL]: { status: 422, body: { detail: [] } },
    })
    expect(screen.getByRole('heading', { level: 1, name: 'Driver' })).toBeVisible()
    expect(screen.getByRole('status')).toBeVisible()

    expect(await screen.findByRole('alert')).toBeVisible()
  })

  it('shows an empty message when no season has data', async () => {
    renderDriverPage('/drivers/driver_one', {
      '/api/status': status({ season: null, standings_season: null }),
    })

    expect(await screen.findByText('No season data yet.')).toBeVisible()
  })
})
