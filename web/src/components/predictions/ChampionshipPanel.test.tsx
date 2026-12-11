import { screen } from '@testing-library/react'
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

describe('ChampionshipPanel', () => {
  it('states what is left of the season above the projection', async () => {
    renderPanel(prediction())

    expect(await screen.findByText('After round 5, 17 races and 4 sprints left')).toBeVisible()
    const rows = screen.getAllByRole('listitem')
    expect(rows[0]).toHaveTextContent('1Given One100.0 now412.6 projected')
    expect(rows[1]).toHaveTextContent('2Given Two90.0 now380.0 projected')
  })

  it('uses the singular for one race and one sprint', async () => {
    renderPanel(prediction({ remaining_races: 1, remaining_sprints: 1 }))

    expect(await screen.findByText('After round 5, 1 race and 1 sprint left')).toBeVisible()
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
    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent('1Given One412.6 points')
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
    expect(screen.queryByRole('list')).toBeNull()
  })

  it('shows a loading state first and an error message on failure', async () => {
    renderPanel({ status: 422, body: { detail: [] } })
    expect(screen.getByRole('status')).toBeVisible()

    expect(await screen.findByRole('alert')).toBeVisible()
  })
})
