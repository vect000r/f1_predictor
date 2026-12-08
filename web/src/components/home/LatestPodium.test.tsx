import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { DriverRef, ResultRow, StatusResponse } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import LatestPodium from './LatestPodium'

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

function row(position: number | null, family: string, points: number): ResultRow {
  const driver: DriverRef = { id: family, code: null, given_name: 'Test', family_name: family }
  return {
    position,
    position_text: String(position),
    driver,
    constructor: { id: 'team_a', name: 'Team A' },
    car_number: null,
    grid: null,
    points,
    status: null,
    laps: null,
    source: 'jolpica',
  }
}

const RACE = {
  season: 2031,
  round: 4,
  name: 'Test Grand Prix',
  results: {
    qualifying: [],
    sprint: [],
    race: [row(4, 'Fourth', 12), row(2, 'Second', 18), row(null, 'Retired', 0), row(1, 'First', 25), row(3, 'Third', 15)],
  },
}

describe('LatestPodium', () => {
  it('shows the top three in finishing order with their points', async () => {
    renderWithProviders(<LatestPodium />, {
      responses: { '/api/status': status({}), '/api/seasons/2031/races/4': RACE },
    })

    const items = within(await screen.findByRole('list')).getAllByRole('listitem')

    expect(items.map((item) => item.textContent)).toEqual([
      '1TFTest First25 pts',
      '2TSTest Second18 pts',
      '3TTTest Third15 pts',
    ])
    expect(screen.getByRole('heading', { name: /Test Grand Prix/ })).toBeVisible()
  })

  it('is hidden without a completed round', async () => {
    renderWithProviders(<LatestPodium />, {
      responses: { '/api/status': status({ latest_completed_round: null }) },
    })

    await screen.findByRole('status')
    await new Promise((resolve) => setTimeout(resolve, 0))

    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows an error when the race cannot be loaded', async () => {
    renderWithProviders(<LatestPodium />, { responses: { '/api/status': status({}) } })

    expect(await screen.findByRole('alert')).toBeVisible()
  })
})
