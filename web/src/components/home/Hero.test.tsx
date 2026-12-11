import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../../test/render'
import Hero from './Hero'

const STATUS = {
  phase: 'in_season',
  season: 2031,
  standings_season: 2031,
  latest_completed_round: 4,
  next_event: null,
  last_sync_at: null,
  last_sync_status: null,
}

const STANDINGS = {
  season: 2031,
  round: 4,
  standings: [
    {
      position: 1,
      driver: { id: 'a', code: null, given_name: 'Test', family_name: 'Leader' },
      constructor: { id: 't', name: 'Team One' },
      points: 90,
      wins: 2,
    },
  ],
}

function renderHero(responses: Record<string, unknown>) {
  renderWithProviders(<Hero />, { responses })
}

describe('Hero', () => {
  it('shows the headline and the leader as P1 with team and points', async () => {
    renderHero({ '/api/status': STATUS, '/api/seasons/2031/standings/drivers': STANDINGS })

    const block = await screen.findByRole('region', { name: 'Championship leader' })

    expect(block).toHaveTextContent('P1')
    expect(within(block).getByText('Test Leader')).toBeVisible()
    expect(block).toHaveTextContent('Team One · 90 pts')
    expect(screen.getByRole('heading', { level: 1, name: 'Leader leads the championship.' })).toBeVisible()
  })

  it('calls the leader champion once the season is over', async () => {
    renderHero({
      '/api/status': { ...STATUS, phase: 'off_season' },
      '/api/seasons/2031/standings/drivers': STANDINGS,
    })

    expect(await screen.findByRole('region', { name: 'Champion' })).toBeVisible()
  })

  it('shows the opening race before the season', async () => {
    renderHero({
      '/api/status': { ...STATUS, phase: 'pre_season', standings_season: null },
      '/api/seasons/2031/schedule': {
        season: 2031,
        races: [{ round: 1, name: 'Opening Grand Prix', date: '2031-03-01', status: 'upcoming' }],
      },
    })

    const block = await screen.findByRole('region', { name: 'Next race' })

    expect(within(block).getByText('Opening Grand Prix')).toBeVisible()
    expect(block).toHaveTextContent('Round1')
  })

  it('keeps a headline and reports the error when the status fails', async () => {
    renderHero({ '/api/status': { status: 422, body: { detail: [] } } })

    expect(await screen.findByRole('alert')).toBeVisible()
    expect(screen.getByRole('heading', { level: 1 })).toBeVisible()
  })
})
