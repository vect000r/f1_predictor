import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { formatDate } from '../../lib/format'
import { renderWithProviders } from '../../test/render'
import IssueStrip from './IssueStrip'

const STATUS = {
  phase: 'in_season',
  season: 2031,
  standings_season: 2031,
  latest_completed_round: 2,
  next_event: null,
  last_sync_at: '2031-04-02T19:51:30Z',
  last_sync_status: 'ok',
}

function race(round: number, status: string) {
  return { round, status, date: `2031-0${round}-10` }
}

const SCHEDULE = {
  season: 2031,
  races: [race(1, 'completed'), race(2, 'completed'), race(3, 'cancelled'), race(4, 'upcoming')],
}

function renderStrip(status: unknown) {
  renderWithProviders(<IssueStrip />, {
    responses: { '/api/status': status, '/api/seasons/2031/schedule': SCHEDULE },
  })
}

describe('IssueStrip', () => {
  it('shows season, progress without cancelled rounds and the sync time in UTC', async () => {
    renderStrip(STATUS)

    expect(await screen.findByText('Round 2 of 3')).toBeVisible()
    expect(screen.getByText('Season 2031')).toBeVisible()
    expect(screen.getByText('Data synced 19:51 UTC')).toBeVisible()
  })

  it('announces the opening date before the season starts', async () => {
    renderStrip({ ...STATUS, phase: 'pre_season', latest_completed_round: null })

    expect(await screen.findByText(`Season opens ${formatDate('2031-01-10')}`)).toBeVisible()
    expect(screen.queryByText(/Round/)).not.toBeInTheDocument()
  })

  it('hides the sync time when there was no sync', async () => {
    renderStrip({ ...STATUS, last_sync_at: null })

    expect(await screen.findByText('Round 2 of 3')).toBeVisible()
    expect(screen.queryByText(/Data synced/)).not.toBeInTheDocument()
  })

  it('stays empty when the status request fails', async () => {
    renderStrip({ status: 500, body: { detail: 'broken' } })

    await waitFor(() => expect(fetch).toHaveBeenCalled())
    expect(screen.getByTestId('issue-strip')).toBeEmptyDOMElement()
  })
})
