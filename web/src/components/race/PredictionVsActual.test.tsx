import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { RacePredictionEntry, RacePredictionResponse } from '../../api/types'
import { renderWithProviders } from '../../test/render'
import PredictionVsActual from './PredictionVsActual'

const PREDICTION_URL = '/api/predictions/race?season=2031&round=4'

function entry(id: string, predicted: number, actual: number | null): RacePredictionEntry {
  return {
    predicted_position: predicted,
    driver: { id, code: null, given_name: id, family_name: 'Driver' },
    constructor: { id: 'team_one', name: 'Team One' },
    actual_position: actual,
  }
}

function prediction(overrides: Partial<RacePredictionResponse>): RacePredictionResponse {
  return {
    season: 2031,
    round: 4,
    race_name: 'Test Grand Prix',
    state: 'completed',
    unavailable_reason: null,
    basis: 'qualifying',
    entries: [],
    backtest: null,
    ...overrides,
  }
}

function renderView(body: RacePredictionResponse) {
  return renderWithProviders(<PredictionVsActual season={2031} round={4} />, {
    responses: { [PREDICTION_URL]: body },
  })
}

function rowCells(index: number): (string | undefined)[] {
  return within(screen.getAllByRole('row')[index])
    .getAllByRole('cell')
    .map((cell) => cell.textContent?.trim())
}

describe('PredictionVsActual', () => {
  it('shows predicted, actual and the signed difference and the average error', async () => {
    renderView(
      prediction({
        entries: [entry('a', 1, 3), entry('b', 2, 1), entry('c', 3, 3), entry('d', 4, null)],
      }),
    )

    expect(await screen.findByText('Average error: 1.0 positions')).toBeVisible()
    expect(rowCells(1)).toEqual(['P1ADa Driver', 'P3+2'])
    expect(rowCells(2)).toEqual(['P2BDb Driver', 'P1-1'])
    expect(rowCells(3)).toEqual(['P3CDc Driver', 'P3Exact'])
    expect(rowCells(4)).toEqual(['P4DDd Driver', '-'])
    expect(screen.getAllByRole('row')[3]).toHaveClass('text-pennred')
    expect(screen.getAllByRole('row')[1]).not.toHaveClass('text-pennred')
  })

  it('shows the basis label', async () => {
    renderView(prediction({ basis: 'form', entries: [entry('a', 1, 1)] }))

    expect(await screen.findByText('Based on recent form')).toBeVisible()
  })

  it('shows only the predicted order for an upcoming race', async () => {
    renderView(
      prediction({ state: 'upcoming', entries: [entry('a', 1, null), entry('b', 2, null)] }),
    )

    expect(await screen.findByRole('heading', { name: 'Prediction' })).toBeVisible()
    expect(screen.queryByText(/Average error/)).not.toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: 'Actual' })).not.toBeInTheDocument()
    expect(rowCells(1)).toEqual(['P1ADa Driver'])
  })

  it('renders nothing when the prediction is unavailable', async () => {
    renderView(
      prediction({ state: 'unavailable', unavailable_reason: 'insufficient_data', basis: null }),
    )

    await waitFor(() => expect(fetch).toHaveBeenCalled())
    await new Promise((resolve) => setTimeout(resolve, 0))

    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
