import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router'
import type { RaceDetail } from '../api/types'
import { formatDateTime } from '../lib/format'
import { renderWithProviders } from '../test/render'
import RacePage from './RacePage'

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
    expect(screen.getByText('Round 4')).toBeVisible()
    expect(screen.getByText('Test Circuit, Testville, Testland')).toBeVisible()
    expect(screen.getByText('Completed')).toBeVisible()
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
      `Qualifying${formatDateTime(QUALIFYING_START)}`,
      `Race${formatDateTime(RACE_START)}`,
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

  it.each(['/races/2031/abc', '/races/abc/4', '/races/2031/0', '/races/2031/4.5'])(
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
})
