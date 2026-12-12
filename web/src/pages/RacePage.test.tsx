import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { Route, Routes } from 'react-router'
import type { QualifyingRow, RaceDetail, ResultRow } from '../api/types'
import { formatDate, formatDateTime } from '../lib/format'
import { PRACTICE_ONE, RACE_PACE } from '../test/pace'
import { renderWithProviders } from '../test/render'
import RacePage from './RacePage'

vi.mock('../components/motion/Reveal', () => ({
  default: ({ children }: { children: ReactNode }) => <div data-testid="reveal">{children}</div>,
}))

const RACE_URL = '/api/seasons/2031/races/4'
const QUALIFYING_START = '2031-03-15T05:00:00Z'
const RACE_START = '2031-03-16T14:00:00Z'

function raceDetail(overrides: Partial<RaceDetail> = {}): RaceDetail {
  return {
    season: 2031,
    round: 4,
    name: 'Test Grand Prix',
    date: '2031-03-16',
    circuit: { id: 'circuit', name: 'Test Circuit', locality: 'Testville', country: 'Testland' },
    has_sprint: false,
    status: 'completed',
    sessions: [
      { kind: 'qualifying', starts_at: QUALIFYING_START, has_results: true },
      { kind: 'race', starts_at: RACE_START, has_results: true },
    ],
    results: { qualifying: [], sprint: [], race: [] },
    ...overrides,
  }
}

const DRIVER_ONE = { id: 'one', code: 'ONE', given_name: 'Ada', family_name: 'Alpha' }
const DRIVER_TWO = { id: 'two', code: null, given_name: 'Bo', family_name: 'Beta' }
const TEAM = { id: 'team_one', name: 'Team One' }

function resultRow(overrides: Partial<Omit<ResultRow, 'constructor'>> = {}): ResultRow {
  return {
    position: 1,
    position_text: '1',
    driver: DRIVER_ONE,
    constructor: TEAM,
    car_number: 7,
    grid: 3,
    points: 25,
    status: 'Finished',
    laps: 50,
    source: 'jolpica',
    ...overrides,
  }
}

const QUALIFYING_ROW: QualifyingRow = {
  position: 1,
  driver: DRIVER_ONE,
  constructor: TEAM,
  car_number: 7,
  q1: '1:20.100',
  q2: '1:19.500',
  q3: '1:19.000',
}

function bothTimes(iso: string): string {
  return `${formatDateTime(iso, { timeZone: 'UTC' })} UTC${formatDateTime(iso)} local`
}

function renderRacePage(route: string, responses: Record<string, unknown> = {}) {
  return renderWithProviders(
    <Routes>
      <Route path="/races/:season/:round" element={<RacePage />} />
    </Routes>,
    { route, responses },
  )
}

describe('RacePage', () => {
  it('shows the race header with the circuit and the status badge', async () => {
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail() })

    expect(await screen.findByRole('heading', { level: 1, name: 'Test Grand Prix' })).toBeVisible()
    expect(screen.getByText(`Round 4 · ${formatDate('2031-03-16')}`)).toBeVisible()
    expect(screen.getByText('Test Circuit, Testville, Testland')).toBeVisible()
    expect(screen.getByText('Completed')).toBeVisible()
  })

  it('reveals the sessions section like the result sections', async () => {
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail() })

    const heading = await screen.findByRole('heading', { name: 'Sessions' })

    expect(heading.closest('[data-testid="reveal"]')).not.toBeNull()
  })

  it('leaves out a missing locality or country', async () => {
    const circuit = { id: 'circuit', name: 'Test Circuit', locality: null, country: 'Testland' }
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ circuit }) })

    expect(await screen.findByText('Test Circuit, Testland')).toBeVisible()
  })

  it('lists every session with its kind and local time', async () => {
    const sessions = [
      { kind: 'sprint_qualifying' as const, starts_at: null, has_results: false },
      { kind: 'qualifying' as const, starts_at: QUALIFYING_START, has_results: true },
      { kind: 'race' as const, starts_at: RACE_START, has_results: true },
    ]
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ sessions }) })

    const items = await screen.findAllByRole('listitem')

    expect(items.map((item) => item.textContent)).toEqual([
      'Sprint qualifyingTime to be confirmed',
      `Qualifying${bothTimes(QUALIFYING_START)}`,
      `Race${bothTimes(RACE_START)}`,
    ])
    expect(items[2].querySelector('time')).toHaveAttribute('datetime', RACE_START)
  })

  it('shows a loading state first', () => {
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail() })

    expect(screen.getByRole('status')).toBeVisible()
  })

  it('shows the not-found message with a link to the schedule for a 404', async () => {
    renderRacePage('/races/2031/4')

    expect(await screen.findByRole('heading', { name: 'Race not found' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Back to the schedule' })).toHaveAttribute(
      'href',
      '/schedule',
    )
  })

  it.each([
    '/races/2031/abc',
    '/races/abc/4',
    '/races/2031/0',
    '/races/2031/4.5',
    '/races/2031/12345678901234567890',
    '/races/12345678901234567890/4',
  ])(
    'shows the not-found message without a request for %s',
    (route) => {
      renderRacePage(route, { [RACE_URL]: raceDetail() })

      expect(screen.getByRole('heading', { name: 'Race not found' })).toBeVisible()
      expect(fetch).not.toHaveBeenCalled()
    },
  )

  it('shows an error message for other failures', async () => {
    renderRacePage('/races/2031/4', { [RACE_URL]: { status: 422, body: { detail: [] } } })

    expect(await screen.findByRole('alert')).toBeVisible()
  })

  it('shows the race, sprint and qualifying sections in that order', async () => {
    const results = {
      qualifying: [QUALIFYING_ROW],
      sprint: [resultRow()],
      race: [resultRow()],
    }
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ has_sprint: true, results }) })

    await screen.findByRole('heading', { name: 'Race' })
    const headings = screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)

    expect(headings).toEqual(['Race', 'Sprint', 'Qualifying', 'Sessions'])
  })

  it('leaves out the sprint section for a race without a sprint', async () => {
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail() })

    await screen.findByRole('heading', { name: 'Race' })

    expect(screen.queryByRole('heading', { name: 'Sprint' })).not.toBeInTheDocument()
  })

  it('shows the empty state in each section without results', async () => {
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ has_sprint: true }) })

    expect(await screen.findAllByText('No results yet')).toHaveLength(3)
  })

  it('shows DNF, gained positions and the provisional badge in the race table', async () => {
    const race = [
      resultRow({ source: 'openf1' }),
      resultRow({ position: null, position_text: 'R', driver: DRIVER_TWO, grid: 1 }),
    ]
    const results = { qualifying: [], sprint: [], race }
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ results }) })

    const table = await screen.findByRole('table', { name: 'Race' })
    const rows = within(table).getAllByRole('row')

    expect(within(rows[1]).getByText('+2')).toBeVisible()
    expect(within(rows[1]).getByText('Provisional')).toBeVisible()
    expect(within(rows[2]).getByText('DNF')).toBeVisible()
    expect(within(rows[2]).queryByText('Provisional')).not.toBeInTheDocument()
  })

  it('shows the qualifying times', async () => {
    const results = { qualifying: [QUALIFYING_ROW], sprint: [], race: [] }
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ results }) })

    const table = await screen.findByRole('table', { name: 'Qualifying' })

    expect(within(table).getByText('1:19.000')).toBeVisible()
  })

  it('shows the prediction comparison for the race', async () => {
    const prediction = {
      season: 2031,
      round: 4,
      race_name: 'Test Grand Prix',
      state: 'completed',
      unavailable_reason: null,
      basis: 'qualifying',
      entries: [
        { predicted_position: 1, driver: DRIVER_ONE, constructor: TEAM, actual_position: 2 },
      ],
      backtest: null,
    }
    renderRacePage('/races/2031/4', {
      [RACE_URL]: raceDetail(),
      '/api/predictions/race?season=2031&round=4': prediction,
    })

    expect(await screen.findByRole('heading', { name: 'Prediction vs actual' })).toBeVisible()
    expect(screen.getByText('Average error: 1.0 positions')).toBeVisible()
  })

  it('leaves out the prediction when it is unavailable', async () => {
    renderRacePage('/races/2031/4', {
      [RACE_URL]: raceDetail(),
      '/api/predictions/race?season=2031&round=4': {
        season: null,
        round: null,
        race_name: null,
        state: 'unavailable',
        unavailable_reason: 'insufficient_data',
        basis: null,
        entries: [],
        backtest: null,
      },
    })

    await screen.findByRole('heading', { name: 'Sessions' })

    expect(screen.queryByRole('heading', { name: /Prediction/ })).not.toBeInTheDocument()
  })

  it('names the winner in a block above the race table', async () => {
    const results = { qualifying: [], sprint: [], race: [resultRow()] }
    renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail({ results }) })

    const winner = await screen.findByRole('group', { name: 'Race winner' })

    expect(winner).toHaveTextContent('P1')
    expect(winner).toHaveTextContent('Ada Alpha')
    expect(winner).toHaveTextContent('Team One')
    expect(winner).toHaveTextContent('25 points')
  })

  describe('pace section', () => {
    const PACE_URL = '/api/races/2031/4/pace'

    it('shows the latest practice session first and switches on request', async () => {
      renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail(), [PACE_URL]: RACE_PACE })

      expect(await screen.findByRole('heading', { name: 'Pace' })).toBeVisible()
      expect(screen.getByRole('button', { name: 'Practice 2' })).toHaveAttribute(
        'aria-pressed',
        'true',
      )
      expect(screen.getByRole('table', { name: 'Practice 2 long-run pace' })).toBeVisible()
      expect(screen.queryByRole('button', { name: 'Qualifying' })).not.toBeInTheDocument()

      await userEvent.click(screen.getByRole('button', { name: 'Practice 1' }))

      expect(screen.getByRole('table', { name: 'Practice 1 long-run pace' })).toBeVisible()
      expect(screen.getByRole('heading', { name: 'Tyre degradation' })).toBeVisible()
    })

    it('follows the Race results and comes before the prediction', async () => {
      renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail(), [PACE_URL]: RACE_PACE })

      const pace = await screen.findByRole('heading', { name: 'Pace' })
      const qualifying = screen.getByRole('heading', { name: 'Qualifying' })

      expect(qualifying.compareDocumentPosition(pace)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    })

    it.each([
      ['the endpoint has no sessions', { ...RACE_PACE, sessions: [] }],
      ['no practice session has long-run pace', { ...RACE_PACE, sessions: [{ type: 'qualifying', drivers: PRACTICE_ONE.drivers }] }],
    ])('is not rendered when %s', async (_name, body) => {
      renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail(), [PACE_URL]: body })
      await screen.findByRole('heading', { name: 'Sessions' })
      await vi.waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument())

      expect(screen.queryByRole('heading', { name: 'Pace' })).not.toBeInTheDocument()
    })

    it('is not rendered for a race without pace data', async () => {
      renderRacePage('/races/2031/4', { [RACE_URL]: raceDetail() })
      await screen.findByRole('heading', { name: 'Sessions' })
      await vi.waitFor(() => expect(screen.queryByRole('status')).not.toBeInTheDocument())

      expect(screen.queryByRole('heading', { name: 'Pace' })).not.toBeInTheDocument()
      expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    })

    it('shows an error message when the pace request fails', async () => {
      renderRacePage('/races/2031/4', {
        [RACE_URL]: raceDetail(),
        [PACE_URL]: { status: 400, body: { detail: 'bad' } },
      })

      expect(await screen.findByRole('alert')).toBeVisible()
    })
  })
})
