import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { StatusResponse } from '../../api/types'
import { formatDateTime } from '../../lib/format'
import { renderWithProviders } from '../../test/render'
import NextEventCard from './NextEventCard'

const STARTS_AT = '2031-04-12T14:00:00Z'
const NOW = new Date('2031-04-09T14:00:00Z')

function status(overrides: Partial<StatusResponse>): StatusResponse {
  return {
    phase: 'in_season',
    season: 2031,
    standings_season: 2031,
    latest_completed_round: 4,
    next_event: { season: 2031, round: 5, race_name: 'Test Grand Prix', session: 'qualifying', starts_at: STARTS_AT },
    last_sync_at: null,
    last_sync_status: null,
    ...overrides,
  }
}

function renderCard(response: unknown) {
  return renderWithProviders(<NextEventCard now={NOW} />, { responses: { '/api/status': response } })
}

describe('NextEventCard', () => {
  it('shows the race, a readable session name, the local time and the relative time', async () => {
    renderCard(status({}))

    expect(await screen.findByText('Test Grand Prix')).toBeVisible()
    expect(screen.getByText(/Qualifying/)).toBeVisible()
    expect(screen.getByText(formatDateTime(STARTS_AT))).toHaveAttribute('datetime', STARTS_AT)
    expect(screen.getByText('in 3 days')).toBeVisible()
  })

  it('shows the fallback text without a next event', async () => {
    renderCard(status({ next_event: null }))

    expect(await screen.findByText('No upcoming sessions scheduled yet.')).toBeVisible()
  })

  it('shows a loading state first and an error when the status fails', async () => {
    renderCard({ status: 422, body: { detail: [] } })

    expect(screen.getByRole('status')).toBeVisible()
    expect(await screen.findByRole('alert')).toBeVisible()
  })
})
