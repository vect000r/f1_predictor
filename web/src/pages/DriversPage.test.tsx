import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import type { ConstructorRef, DriverListEntry, DriverRef } from '../api/types'
import { readableTeamColor, teamColor } from '../lib/teamColors'
import { renderWithProviders } from '../test/render'
import DriversPage from './DriversPage'

const STANDINGS_SEASON = 2031
const CURRENT_SEASON = 2032
const URL_SEASON = 2033
const OVERSIZED_SEASON = '12345678901234567890'
const TEAM_A = { id: 'team_a', name: 'Team A' }
const TEAM_B = { id: 'team_b', name: 'Team B' }

function entry(
  driver: DriverRef,
  permanentNumber: number | null,
  team: ConstructorRef | null,
  standing: DriverListEntry['standing'],
): DriverListEntry {
  return {
    driver,
    nationality: null,
    permanent_number: permanentNumber,
    constructor: team,
    standing,
  }
}

const DRIVERS = [
  entry({ id: 'ann_one', code: 'ONE', given_name: 'Ann', family_name: 'One' }, 7, TEAM_A, {
    position: 1,
    points: 25,
  }),
  entry({ id: 'bob_two', code: null, given_name: 'Bob', family_name: 'Two' }, null, null, {
    position: null,
    points: 12.5,
  }),
  entry({ id: 'cat_three', code: 'CAT', given_name: 'Cat', family_name: 'Three' }, 3, TEAM_B, null),
]
const STATUS = {
  phase: 'in_season',
  season: CURRENT_SEASON,
  standings_season: STANDINGS_SEASON,
  latest_completed_round: 1,
  next_event: null,
  last_sync_at: null,
  last_sync_status: null,
}
const SEASONS = {
  seasons: [URL_SEASON, CURRENT_SEASON, STANDINGS_SEASON].map((year) => ({
    year,
    rounds: 5,
    completed_rounds: 1,
  })),
}

function driversPath(year: number | string) {
  return `/api/seasons/${year}/drivers`
}

const RESPONSES = {
  '/api/status': STATUS,
  '/api/seasons': SEASONS,
  [driversPath(STANDINGS_SEASON)]: { season: STANDINGS_SEASON, drivers: DRIVERS },
  [driversPath(CURRENT_SEASON)]: { season: CURRENT_SEASON, drivers: DRIVERS },
  [driversPath(URL_SEASON)]: { season: URL_SEASON, drivers: DRIVERS },
}

function LocationSearch() {
  return <span data-testid="location">{useLocation().search}</span>
}

function renderDrivers(route = '/drivers', responses: Record<string, unknown> = RESPONSES) {
  return renderWithProviders(
    <>
      <DriversPage />
      <LocationSearch />
    </>,
    { route, responses },
  )
}

function cardFor(name: string) {
  return screen.findByRole('link', { name: new RegExp(name) })
}

describe('DriversPage', () => {
  it('colours each number with a readable version of the team colour', async () => {
    const drivers = [
      entry(
        { id: 'dee_four', code: null, given_name: 'Dee', family_name: 'Four' },
        44,
        { id: 'mercedes', name: 'Mercedes' },
        null,
      ),
    ]
    renderWithProviders(<DriversPage />, {
      route: `/?season=${URL_SEASON}`,
      responses: { ...RESPONSES, [driversPath(URL_SEASON)]: { season: URL_SEASON, drivers } },
    })

    expect(await screen.findByText('44')).toHaveStyle({
      color: readableTeamColor(teamColor('mercedes'), 32, true),
    })
  })

  it('shows a card per driver in API order, each linking to the driver page', async () => {
    renderDrivers()

    await cardFor('Ann One')

    const links = screen.getAllByRole('link')
    expect(links.map((link) => link.getAttribute('href'))).toEqual(
      DRIVERS.map(({ driver }) => `/drivers/${driver.id}?season=${STANDINGS_SEASON}`),
    )
    expect(links.map((link) => link.textContent)).toEqual([
      '7Ann OneTeam AP1 · 25 pts',
      'Bob Two12.5 pts',
      '3Cat ThreeTeam B',
    ])
  })

  it.each([
    ['Ann One', [/^7/, /Team A/, /P1 · 25 pts/], []],
    ['Bob Two', [/^Bob/, /12\.5 pts/], [/P\d/, /Team/]],
    ['Cat Three', [/^3/, /Team B/], [/P\d/, /pts/]],
  ])('shows the right details on the card of %s', async (name, present, absent) => {
    renderDrivers()

    const card = await cardFor(name)

    present.forEach((pattern) => expect(card).toHaveTextContent(pattern))
    absent.forEach((pattern) => expect(card).not.toHaveTextContent(pattern))
  })

  it.each([
    ['uses the standings season first', '/drivers', STANDINGS_SEASON],
    ['prefers the season in the URL', `/drivers?season=${URL_SEASON}`, URL_SEASON],
    ['ignores an invalid season in the URL', '/drivers?season=abc', STANDINGS_SEASON],
    ['ignores an oversized season in the URL', `/drivers?season=${OVERSIZED_SEASON}`, STANDINGS_SEASON],
  ])('%s', async (_title, route, season) => {
    renderDrivers(route)

    await cardFor('Ann One')

    expect(fetch).toHaveBeenCalledWith(driversPath(season), expect.anything())
    expect(fetch).not.toHaveBeenCalledWith(driversPath(OVERSIZED_SEASON), expect.anything())
    expect(screen.getByRole('combobox', { name: 'Season' })).toHaveValue(String(season))
  })

  it('falls back to the status season without a standings season', async () => {
    renderDrivers('/drivers', {
      ...RESPONSES,
      '/api/status': { ...STATUS, standings_season: null },
    })

    await cardFor('Ann One')

    expect(fetch).toHaveBeenCalledWith(driversPath(CURRENT_SEASON), expect.anything())
  })

  it('changing the season updates the URL and loads that season', async () => {
    renderDrivers()
    await cardFor('Ann One')

    await userEvent.selectOptions(
      screen.getByRole('combobox', { name: 'Season' }),
      String(CURRENT_SEASON),
    )

    await vi.waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(driversPath(CURRENT_SEASON), expect.anything()),
    )
    expect(screen.getByTestId('location')).toHaveTextContent(`?season=${CURRENT_SEASON}`)
  })

  it('shows a loading state first', () => {
    renderDrivers()

    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it.each([
    [
      'a season without drivers',
      { [driversPath(STANDINGS_SEASON)]: { season: STANDINGS_SEASON, drivers: [] } },
      'No drivers in this season yet.',
    ],
    [
      'no season at all',
      { '/api/status': { ...STATUS, season: null, standings_season: null } },
      'No driver data yet.',
    ],
    [
      'an unknown season',
      { [driversPath(STANDINGS_SEASON)]: { status: 404, body: {} } },
      'Season not found.',
    ],
    [
      'a failing request',
      { [driversPath(STANDINGS_SEASON)]: { status: 400, body: {} } },
      'Something went wrong. Please try again.',
    ],
    [
      'a failing status',
      { '/api/status': { status: 400, body: {} } },
      'Something went wrong. Please try again.',
    ],
  ])('shows the right message for %s', async (_title, overrides, message) => {
    renderDrivers('/drivers', { ...RESPONSES, ...overrides })

    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(screen.queryAllByRole('link')).toHaveLength(0)
  })
})
