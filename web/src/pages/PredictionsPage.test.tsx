import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../test/render'
import PredictionsPage from './PredictionsPage'

const PREDICTION = {
  season: 2031,
  round: 4,
  race_name: 'Test Grand Prix',
  state: 'upcoming',
  unavailable_reason: null,
  basis: 'form',
  entries: [],
  backtest: null,
}

describe('PredictionsPage', () => {
  it('shows the heading and the race prediction panel', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: { '/api/predictions/race': PREDICTION },
    })

    expect(screen.getByRole('heading', { level: 1, name: 'Predictions' })).toBeVisible()
    expect(await screen.findByRole('region', { name: 'Race prediction' })).toBeVisible()
  })

  it('keeps the page when the prediction fails to load', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: { '/api/predictions/race': { status: 422, body: { detail: [] } } },
    })

    expect(await screen.findByRole('alert')).toBeVisible()
    expect(screen.getByRole('heading', { level: 1, name: 'Predictions' })).toBeVisible()
  })
})
