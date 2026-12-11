import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { useLocation } from 'react-router'
import type { RaceStatus, RaceSummary, SessionRef } from '../api/types'
import { formatDateTime } from '../lib/format'
import { renderWithProviders } from '../test/render'
import SchedulePage from './SchedulePage'

const SEASON = 2031
const OTHER_SEASON = 2032
const OVERSIZED_SEASON = '12345678901234567890'
const TIMED_RACE_START = '2031-03-09T14:00:00Z'
const STATUS = {
  phase: 'in_season',
  season: SEASON,
  standings_season: SEASON,
  latest_completed_round: 1,
  next_event: null,
  last_sync_at: null,
  last_sync_status: null,
}
const SEASONS = {
  seasons: [
    { year: OTHER_SEASON, rounds: 1, completed_rounds: 0 },
    { year: SEASON, rounds: 5, completed_rounds: 1 },
  ],
}

function raceSession(startsAt: string | null): SessionRef {
  return { kind: 'race', starts_at: startsAt, has_results: false }
}

function race(
  round: number,
  status: RaceStatus,
  overrides: Partial<RaceSummary> = {},
): RaceSummary {
  return {
    round,
    name: `Round ${round} Grand Prix`,
    date: '2031-03-09',
    circuit: {
      id: `circuit_${round}`,
      name: `Circuit ${round}`,
      locality: 'Town',
      country: 'Land',
    },
    has_sprint: false,
    status,
    sessions: [raceSession(TIMED_RACE_START)],
    ...overrides,
  }
}

const SCHEDULE = {
  season: SEASON,
  races: [
    race(1, 'completed'),
    race(2, 'in_progress', { has_sprint: true }),
    race(3, 'upcoming', { date: '2031-04-20', sessions: [raceSession(null)] }),
    race(4, 'cancelled'),
  ],
}
const OTHER_SCHEDULE = {
  season: OTHER_SEASON,
  races: [race(1, 'upcoming', { name: 'Opening Grand Prix' })],
}
const RESPONSES = {
  '/api/status': STATUS,
  '/api/seasons': SEASONS,
  [`/api/seasons/${SEASON}/schedule`]: SCHEDULE,
  [`/api/seasons/${OTHER_SEASON}/schedule`]: OTHER_SCHEDULE,
}

function LocationSearch() {
  return <span data-testid="location">{useLocation().search}</span>
}

function renderSchedule(route = '/schedule', responses: Record<string, unknown> = RESPONSES) {
  return renderWithProviders(
    <>
      <SchedulePage />
      <LocationSearch />
    </>,
    { route, responses },
  )
}

async function rowFor(name: string) {
  const link = await screen.findByRole('link', { name: new RegExp(name) })
  return link.closest('li') as HTMLLIElement
}

describe('SchedulePage', () => {
  it('defaults to the season from the status and lists every race', async () => {
    renderSchedule()

    await rowFor('Round 1 Grand Prix')

    expect(screen.getByRole('heading', { level: 1, name: 'The calendar' })).toBeInTheDocument()
    expect(screen.getByText(`Season ${SEASON}`)).toBeInTheDocument()
    const list = screen.getByRole('list', { name: `${SEASON} race calendar` })
    expect(within(list).getAllByRole('listitem')).toHaveLength(SCHEDULE.races.length)
    expect(screen.getByRole('combobox', { name: 'Season' })).toHaveValue(String(SEASON))
  })

  it('shows each status badge in its row', async () => {
    renderSchedule()

    expect(within(await rowFor('Round 1 ')).getByText('Completed')).toBeInTheDocument()
    expect(within(await rowFor('Round 2 ')).getByText('In progress')).toBeInTheDocument()
    expect(within(await rowFor('Round 3 ')).getByText('Upcoming')).toBeInTheDocument()
    expect(within(await rowFor('Round 4 ')).getByText('Cancelled')).toBeInTheDocument()
  })

  it('marks only sprint weekends', async () => {
    renderSchedule()

    await rowFor('Round 1 ')

    expect(within(await rowFor('Round 2 ')).getByText('Sprint')).toBeInTheDocument()
    expect(screen.getAllByText('Sprint')).toHaveLength(1)
  })

  it('links every race to its page and strikes a cancelled race through', async () => {
    renderSchedule()

    const link = await screen.findByRole('link', {
      name: 'Round 2 Grand Prix',
    })
    const cancelled = screen.getByRole('link', { name: 'Round 4 Grand Prix' })

    expect(link).toHaveAttribute('href', `/races/${SEASON}/2`)
    expect(cancelled).toHaveClass('line-through')
    expect(link).not.toHaveClass('line-through')
  })

  it('shows locality and country of the circuit', async () => {
    renderSchedule()

    expect(within(await rowFor('Round 1 ')).getByText('Town, Land')).toBeInTheDocument()
  })

  it('falls back to the circuit name when the place is unknown', async () => {
    const unknownPlace = race(1, 'upcoming', {
      circuit: {
        id: 'circuit_x',
        name: 'Mystery Circuit',
        locality: null,
        country: null,
      },
    })
    renderSchedule('/schedule', {
      ...RESPONSES,
      [`/api/seasons/${SEASON}/schedule`]: {
        season: SEASON,
        races: [unknownPlace],
      },
    })

    expect(within(await rowFor('Round 1 ')).getByText('Mystery Circuit')).toBeInTheDocument()
  })

  it('shows the local date and time from the race session start', async () => {
    renderSchedule()

    expect(
      within(await rowFor('Round 1 ')).getByText(formatDateTime(TIMED_RACE_START)),
    ).toBeInTheDocument()
  })

  it('shows only the day when the race has no start time', async () => {
    renderSchedule()

    const row = await rowFor('Round 3 ')

    expect(within(row).getByText('Apr 20, 2031')).toBeInTheDocument()
    expect(row).not.toHaveTextContent(':')
  })

  it('marks only the first race still to be run as next', async () => {
    renderSchedule()

    const next = await rowFor('Round 2 ')

    expect(within(next).getByText('Next')).toBeInTheDocument()
    expect(next).toHaveAttribute('aria-current', 'true')
    expect(screen.getAllByText('Next')).toHaveLength(1)
  })

  it('uses the season in the URL instead of the status season', async () => {
    renderSchedule(`/schedule?season=${OTHER_SEASON}`)

    expect(await screen.findByRole('link', { name: 'Opening Grand Prix' })).toHaveAttribute(
      'href',
      `/races/${OTHER_SEASON}/1`,
    )
    expect(screen.getByRole('combobox', { name: 'Season' })).toHaveValue(String(OTHER_SEASON))
  })

  it('ignores an invalid season in the URL', async () => {
    renderSchedule('/schedule?season=abc')

    expect(await screen.findByRole('link', { name: 'Round 1 Grand Prix' })).toBeInTheDocument()
  })

  it('ignores an oversized season in the URL and never requests it', async () => {
    renderSchedule(`/schedule?season=${OVERSIZED_SEASON}`)

    expect(await screen.findByRole('link', { name: 'Round 1 Grand Prix' })).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalledWith(
      expect.stringContaining(OVERSIZED_SEASON),
      expect.anything(),
    )
  })

  it('changing the season updates the URL and fetches that season', async () => {
    renderSchedule()
    await rowFor('Round 1 Grand Prix')
    expect(screen.getByTestId('location')).toHaveTextContent('')

    await userEvent.selectOptions(
      screen.getByRole('combobox', { name: 'Season' }),
      String(OTHER_SEASON),
    )

    expect(await screen.findByRole('link', { name: 'Opening Grand Prix' })).toBeInTheDocument()
    expect(screen.getByTestId('location')).toHaveTextContent(`?season=${OTHER_SEASON}`)
    expect(vi.mocked(fetch)).toHaveBeenCalledWith(
      `/api/seasons/${OTHER_SEASON}/schedule`,
      expect.anything(),
    )
    expect(screen.queryByRole('link', { name: 'Round 1 Grand Prix' })).not.toBeInTheDocument()
  })

  it('shows a loading state first', () => {
    renderSchedule()

    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it('shows a message when there is no season yet', async () => {
    renderSchedule('/schedule', {
      ...RESPONSES,
      '/api/status': {
        ...STATUS,
        phase: 'pre_season',
        season: null,
        standings_season: null,
      },
    })

    expect(await screen.findByText('No schedule data yet.')).toBeInTheDocument()
  })

  it('shows a message for a season without races', async () => {
    renderSchedule('/schedule', {
      ...RESPONSES,
      [`/api/seasons/${SEASON}/schedule`]: { season: SEASON, races: [] },
    })

    expect(await screen.findByText('No races scheduled for this season.')).toBeInTheDocument()
  })

  it('shows an alert when the status cannot be loaded', async () => {
    renderSchedule('/schedule', {
      ...RESPONSES,
      '/api/status': { status: 400, body: {} },
    })

    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })

  it('shows a specific alert for an unknown season', async () => {
    renderSchedule('/schedule?season=2099')

    expect(await screen.findByRole('alert')).toHaveTextContent('Season not found.')
  })

  it('shows an alert when the schedule request fails', async () => {
    renderSchedule('/schedule', {
      ...RESPONSES,
      [`/api/seasons/${SEASON}/schedule`]: { status: 400, body: {} },
    })

    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong')
  })
})
