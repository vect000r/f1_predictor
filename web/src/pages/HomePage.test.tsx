import { screen } from '@testing-library/react'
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

describe('HomePage', () => {
  it('shows the heading and the phase banner', async () => {
    renderWithProviders(<HomePage />, { responses: { '/api/status': STATUS } })

    expect(screen.getByRole('heading', { level: 1, name: 'Home' })).toBeVisible()
    expect(await screen.findByText('2031 season · after round 4')).toBeVisible()
  })

  it('keeps the page when the status fails to load', async () => {
    renderWithProviders(<HomePage />, {
      responses: { '/api/status': { status: 422, body: { detail: [] } } },
    })

    expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0)
    expect(screen.getByRole('heading', { level: 1, name: 'Home' })).toBeVisible()
  })
})
