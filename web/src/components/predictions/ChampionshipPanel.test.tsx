import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ChampionshipPredictionResponse } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import ChampionshipPanel from './ChampionshipPanel'

const DRIVERS = [
  { id: 'driver_one', code: 'ONE', given_name: 'Given', family_name: 'One' },
  { id: 'driver_two', code: null, given_name: 'Given', family_name: 'Two' },
]

function prediction(
  overrides: Partial<ChampionshipPredictionResponse> = {},
): ChampionshipPredictionResponse {
  return {
    season: 2031,
    state: 'projected',
    unavailable_reason: null,
    after_round: 5,
    remaining_races: 17,
    remaining_sprints: 4,
    entries: [
      {
        projected_position: 1,
        driver: DRIVERS[0],
        current_points: 100,
        projected_points: 412.55,
        points_per_race: 20,
      },
      {
        projected_position: 2,
        driver: DRIVERS[1],
        current_points: 90,
        projected_points: 380,
        points_per_race: 18.04,
      },
    ],
    backtest: null,
    ...overrides,
  }
}

function renderPanel(response: unknown) {
  return renderWithProviders(<ChampionshipPanel />, {
    responses: { '/api/predictions/championship': response },
  })
}

function cellTexts(row: HTMLElement) {
  return within(row)
    .getAllByRole('cell')
    .map((cell) => cell.textContent?.trim())
}

describe('ChampionshipPanel', () => {
  it('shows the projection label and the projected table', async () => {
    renderPanel(prediction())

    expect(
      await screen.findByText('Projection after round 5, with 17 races and 4 sprints left'),
    ).toBeVisible()
    const rows = screen.getAllByRole('row').slice(1)
    expect(cellTexts(rows[0])).toEqual([
      '1',
      expect.stringContaining('Given One'),
      '100.0',
      '412.6',
      '20.0',
    ])
    expect(cellTexts(rows[1])).toEqual([
      '2',
      expect.stringContaining('Given Two'),
      '90.0',
      '380.0',
      '18.0',
    ])
    expect(screen.getByRole('columnheader', { name: 'Points per race' })).toBeVisible()
  })

  it('shows the final standings with the final points only', async () => {
    renderPanel(
      prediction({
        state: 'final',
        after_round: 23,
        remaining_races: 0,
        remaining_sprints: 0,
      }),
    )

    expect(await screen.findByText('Final standings: the season is complete')).toBeVisible()
    expect(screen.queryByRole('columnheader', { name: 'Projected points' })).toBeNull()
    const rows = screen.getAllByRole('row').slice(1)
    expect(cellTexts(rows[0])).toEqual(['1', expect.stringContaining('Given One'), '412.6'])
  })

  it.each([
    ['no_completed_rounds', 'No races are complete yet, so there is nothing to project.'],
    ['no_data', 'No championship data yet.'],
  ] as const)('shows a message when unavailable because of %s', async (reason, message) => {
    renderPanel(
      prediction({
        state: 'unavailable',
        unavailable_reason: reason,
        entries: [],
      }),
    )

    expect(await screen.findByText(message)).toBeVisible()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('shows the measured error, or says it is not available yet', async () => {
    const backtest = {
      checkpoints: 20,
      mean_abs_points_error: 31.2,
      mean_abs_position_error: 1.4,
      champion_hit_rate: 0.5,
    }
    const { unmount } = renderPanel(prediction({ backtest }))
    expect(await screen.findByText(/^Tested at 20 points/)).toBeVisible()
    unmount()

    renderPanel(prediction())

    expect(await screen.findByText(/^Error measurement becomes available/)).toBeVisible()
  })

  it('shows a loading state first and an error message on failure', async () => {
    renderPanel({ status: 422, body: { detail: [] } })
    expect(screen.getByRole('status')).toBeVisible()

    expect(await screen.findByRole('alert')).toBeVisible()
  })
})
