import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { StatusResponse } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import PhaseBanner from './PhaseBanner'

function status(overrides: Partial<StatusResponse>): StatusResponse {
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

function renderBanner(response: unknown) {
  return renderWithProviders(<PhaseBanner />, { responses: { '/api/status': response } })
}

describe('PhaseBanner', () => {
  it.each([
    [{ phase: 'in_season' }, '2031 season · after round 4'],
    [{ phase: 'in_season', latest_completed_round: null }, '2031 season'],
    [{ phase: 'off_season', latest_completed_round: 22 }, 'The 2031 season is over. Final standings below.'],
    [{ phase: 'pre_season', latest_completed_round: null }, 'The 2031 season starts soon.'],
    [
      { phase: 'pre_season', season: null, standings_season: null, latest_completed_round: null },
      'No data yet. The first sync is still running.',
    ],
  ] as const)('describes %j', async (overrides, expected) => {
    renderBanner(status(overrides))

    expect(await screen.findByText(expected)).toBeVisible()
  })

  it('takes the season from the API, not from the code', async () => {
    renderBanner(status({ season: 2044, latest_completed_round: 9 }))

    expect(await screen.findByText('2044 season · after round 9')).toBeVisible()
  })

  it('shows a loading state first', () => {
    renderBanner(status({}))

    expect(screen.getByRole('status')).toBeVisible()
  })

  it('shows an error message when the status cannot be loaded', async () => {
    renderBanner({ status: 422, body: { detail: [] } })

    expect(await screen.findByRole('alert')).toBeVisible()
  })
})
