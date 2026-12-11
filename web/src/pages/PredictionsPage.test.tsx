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

const CHAMPIONSHIP = {
  season: 2031,
  state: 'unavailable',
  unavailable_reason: 'no_data',
  after_round: null,
  remaining_races: 0,
  remaining_sprints: 0,
  entries: [],
  backtest: null,
}

describe('PredictionsPage', () => {
  it('shows the heading and the race prediction panel', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': PREDICTION,
        '/api/predictions/championship': CHAMPIONSHIP,
      },
    })

    expect(screen.getByRole('heading', { level: 1, name: 'Predictions' })).toBeVisible()
    expect(await screen.findByRole('region', { name: 'Race prediction' })).toBeVisible()
    expect(await screen.findByRole('region', { name: 'Championship prediction' })).toBeVisible()
  })

  it('says which round the model is looking at', async () => {
    renderWithProviders(<PredictionsPage />, { responses: { '/api/predictions/race': PREDICTION } })

    expect(await screen.findByText('How the model sees round 4.')).toBeVisible()
  })

  it('renders both tables when both predictions are available', async () => {
    const driver = { id: 'a', code: null, given_name: 'Test', family_name: 'Driver' }
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': {
          ...PREDICTION,
          state: 'completed',
          entries: [{ predicted_position: 1, driver, constructor: null, actual_position: 1 }],
        },
        '/api/predictions/championship': {
          ...CHAMPIONSHIP,
          state: 'projected',
          unavailable_reason: null,
          entries: [
            {
              projected_position: 1,
              driver,
              current_points: 10,
              projected_points: 20,
              points_per_race: 5,
            },
          ],
        },
      },
    })

    expect(await screen.findByRole('table', { name: 'Predicted race order' })).toBeVisible()
    expect(await screen.findByRole('table', { name: 'Championship order' })).toBeVisible()
    expect(screen.getAllByRole('cell', { name: '1' }).at(1)).toHaveClass('text-pennred')
  })

  it('states each backtest figure only once', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': {
          ...PREDICTION,
          backtest: {
            races: 5,
            mean_abs_position_error: 2.34,
            spearman_mean: null,
            winner_hit_rate: 0.6,
            podium_overlap: 0.5,
          },
        },
        '/api/predictions/championship': {
          ...CHAMPIONSHIP,
          backtest: {
            checkpoints: 12,
            mean_abs_points_error: 14.26,
            mean_abs_position_error: 1.84,
            champion_hit_rate: 0.75,
          },
        },
      },
    })

    await screen.findByText(/^Tested on 5 past races/)
    await screen.findByText(/^Tested at 12 points/)
    const text = document.body.textContent ?? ''
    for (const figure of ['60%', '2.3', '75%', '14.3']) {
      expect(text.split(figure)).toHaveLength(2)
    }
  })

  it('shows the unavailable message', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: { '/api/predictions/championship': CHAMPIONSHIP },
    })

    expect(await screen.findByText('No championship data yet.')).toBeVisible()
  })

  it('explains how it works and its limits for each point', () => {
    renderWithProviders(<PredictionsPage />, {})

    const section = screen.getByRole('region', {
      name: 'How it works and limits',
    })
    expect(section).toHaveTextContent('simple baselines')
    expect(section).toHaveTextContent('current regulation era')
    expect(section).toHaveTextContent('no confidence score')
    expect(section).toHaveTextContent('Race check: past races are predicted again')
    expect(section).toHaveTextContent('only complete seasons are used')
    expect(section).toHaveTextContent('so it already knows about races that were cancelled later')
    expect(section).toHaveTextContent('ordered by driver ID, not by the official countback')
    expect(section.textContent).not.toMatch(/\b(19|20)\d{2}\b/)
  })

  it('keeps the page when the prediction fails to load', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': { status: 422, body: { detail: [] } },
        '/api/predictions/championship': CHAMPIONSHIP,
      },
    })

    expect(await screen.findByRole('alert')).toBeVisible()
    expect(screen.getByRole('heading', { level: 1, name: 'Predictions' })).toBeVisible()
  })
})
