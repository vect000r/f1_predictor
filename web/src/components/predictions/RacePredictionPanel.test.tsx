import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { RacePredictionResponse } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import RacePredictionPanel from './RacePredictionPanel'

const TEAM = { id: 'team_one', name: 'Team One' }
const DRIVERS = [
  { id: 'driver_one', code: 'ONE', given_name: 'Given', family_name: 'One' },
  { id: 'driver_two', code: null, given_name: 'Given', family_name: 'Two' },
]

function prediction(overrides: Partial<RacePredictionResponse> = {}): RacePredictionResponse {
  return {
    season: 2031,
    round: 4,
    race_name: 'Test Grand Prix',
    state: 'upcoming',
    unavailable_reason: null,
    basis: 'qualifying',
    entries: [
      { predicted_position: 1, driver: DRIVERS[0], constructor: TEAM, actual_position: null },
      { predicted_position: 2, driver: DRIVERS[1], constructor: null, actual_position: null },
    ],
    backtest: null,
    ...overrides,
  }
}

function cellTexts(row: HTMLElement) {
  return within(row)
    .getAllByRole('cell')
    .map((cell) => cell.textContent?.trim())
}

function renderPanel(response: unknown) {
  return renderWithProviders(<RacePredictionPanel />, {
    responses: { '/api/predictions/race': response },
  })
}

describe('RacePredictionPanel', () => {
  it('shows an upcoming prediction with a title that links to the race page', async () => {
    renderPanel(prediction())

    const link = await screen.findByRole('link', { name: 'Test Grand Prix · round 4' })

    expect(link).toHaveAttribute('href', '/races/2031/4')
    expect(screen.queryByRole('columnheader', { name: 'Actual' })).toBeNull()
  })

  it('lists the predicted order with the driver and constructor', async () => {
    renderPanel(prediction())

    const rows = within(await screen.findByRole('table')).getAllByRole('row').slice(1)

    expect(cellTexts(rows[0])).toEqual(['1', 'Given OneTeam One'])
    expect(cellTexts(rows[1])).toEqual(['2', 'Given Two'])
  })

  it('shows the actual positions for a completed race', async () => {
    const entries = [
      { predicted_position: 1, driver: DRIVERS[0], constructor: TEAM, actual_position: 3 },
      { predicted_position: 2, driver: DRIVERS[1], constructor: TEAM, actual_position: null },
    ]
    renderPanel(prediction({ state: 'completed', entries }))

    expect(await screen.findByRole('columnheader', { name: 'Actual' })).toBeVisible()
    const rows = screen.getAllByRole('row').slice(1)
    expect(cellTexts(rows[0])).toEqual(['1', 'Given OneTeam One', '3', '+2'])
    expect(cellTexts(rows[1])).toEqual(['2', 'Given TwoTeam One', '-', '-'])
  })

  it('keeps the title and shows no table when the data is not enough', async () => {
    renderPanel(
      prediction({
        state: 'unavailable',
        unavailable_reason: 'insufficient_data',
        basis: null,
        entries: [],
      }),
    )

    expect(await screen.findByRole('link', { name: 'Test Grand Prix · round 4' })).toBeVisible()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('shows a loading state first and an error message on failure', async () => {
    renderPanel({ status: 422, body: { detail: [] } })
    expect(screen.getByRole('status')).toBeVisible()

    expect(await screen.findByRole('alert')).toBeVisible()
  })
})
