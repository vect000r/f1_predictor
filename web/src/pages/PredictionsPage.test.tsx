import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import {
  ADA,
  MODEL_CHAMPIONSHIP,
  MODEL_RACE,
  QUALIFYING,
  TEAMMATES,
} from '../test/predictions'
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

  it.each([
    [
      'upcoming',
      'Upcoming: Round 4 · Test Grand Prix',
      'The predicted order, based on recent form (average finishing position over recent races).',
    ],
    [
      'completed',
      'Round 4 · Test Grand Prix',
      'The predicted order, based on recent form (average finishing position over recent races), set against the result.',
    ],
  ])('opens an %s race with its round and basis', async (state, kicker, lede) => {
    renderWithProviders(<PredictionsPage />, {
      responses: { '/api/predictions/race': { ...PREDICTION, state } },
    })

    expect(await screen.findByText(kicker)).toBeVisible()
    expect(screen.getByText(lede)).toBeVisible()
  })

  it('names the qualifying basis', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: { '/api/predictions/race': { ...PREDICTION, basis: 'qualifying' } },
    })

    expect(
      await screen.findByText('The predicted order, based on the qualifying order.'),
    ).toBeVisible()
  })

  it.each([
    ['no_races', 'No race data yet.'],
    ['insufficient_data', 'Not enough data to predict this race yet.'],
  ])('explains an unavailable race prediction (%s) without a table', async (reason, message) => {
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': {
          ...PREDICTION,
          state: 'unavailable',
          unavailable_reason: reason,
          basis: null,
        },
        '/api/predictions/championship': CHAMPIONSHIP,
      },
    })

    expect(await screen.findByText(message)).toBeVisible()
    expect(screen.queryByRole('table')).toBeNull()
  })

  it('renders the grid and the projection when both are available', async () => {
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
    expect(await screen.findByRole('list', { name: 'Championship order' })).toBeVisible()
    expect(screen.queryByRole('region', { name: 'Accuracy' })).toBeNull()
  })

  it('shows the accuracy of both predictions', async () => {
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

    expect(await screen.findByLabelText('Race accuracy')).toBeVisible()
    expect(await screen.findByLabelText('Championship accuracy')).toBeVisible()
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
    expect(section).toHaveTextContent('simple statistical baselines')
    expect(section).toHaveTextContent('current regulation era')
    expect(section).toHaveTextContent('No percentages are shown without the model')
    expect(section.textContent).not.toContain('look precise')
    expect(section).toHaveTextContent('Race check: past races are predicted again')
    expect(section).toHaveTextContent('only complete seasons are used')
    expect(section).toHaveTextContent('so it already knows about races that were cancelled later')
    expect(section).toHaveTextContent('ordered by driver ID, not by the official countback')
    expect(section.textContent).not.toMatch(/\b(19|20)\d{2}\b/)
  })

  it('shows the model view when the prediction comes from the model', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': { ...MODEL_RACE, in_sample: true },
        '/api/predictions/qualifying': QUALIFYING,
        '/api/predictions/teammates': TEAMMATES,
        '/api/predictions/championship': MODEL_CHAMPIONSHIP,
      },
    })

    for (const name of [
      'Race probabilities',
      'Qualifying prediction',
      'Teammate battles',
      'Accuracy',
      "Constructors' title",
    ]) {
      expect(await screen.findByRole('region', { name })).toBeVisible()
    }
    expect(screen.getByRole('complementary', { name: 'The model' })).toHaveTextContent(
      'this comparison flatters it',
    )
    expect(screen.getByRole('table', { name: 'Predicted race order' })).toBeVisible()
    expect(
      screen.getByText('The predicted order, based on the model, before qualifying.'),
    ).toBeVisible()
    expect(screen.getByRole('region', { name: 'How it works and limits' })).toHaveTextContent(
      'calibrated against past races. They are estimates, not certainties.',
    )
  })

  it('keeps the baseline view when there is no model', async () => {
    const unavailable = { state: 'unavailable', unavailable_reason: 'no_model', model: null }
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': {
          ...MODEL_RACE,
          basis: 'form',
          model: null,
          calibration: null,
          entries: [{ predicted_position: 1, driver: ADA, constructor: null, actual_position: null }],
        },
        '/api/predictions/qualifying': { ...unavailable, entries: [] },
        '/api/predictions/teammates': { ...unavailable, teams: [] },
        '/api/predictions/championship': CHAMPIONSHIP,
      },
    })

    expect(await screen.findByRole('table', { name: 'Predicted race order' })).toBeVisible()
    expect(screen.getAllByRole('table')).toHaveLength(1)
    for (const name of [
      'Race probabilities',
      'Qualifying prediction',
      'Teammate battles',
      'Accuracy',
      "Constructors' title",
    ]) {
      expect(screen.queryByRole('region', { name })).toBeNull()
    }
    expect(screen.queryByRole('complementary', { name: 'The model' })).toBeNull()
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

  it('gives the chances, qualifying and accuracy the full content width', async () => {
    renderWithProviders(<PredictionsPage />, {
      responses: {
        '/api/predictions/race': MODEL_RACE,
        '/api/predictions/championship': MODEL_CHAMPIONSHIP,
        '/api/predictions/qualifying': QUALIFYING,
        '/api/predictions/teammates': TEAMMATES,
      },
    })

    const howItWorks = await screen.findByRole('region', { name: 'How it works and limits' })
    const columns = (element: HTMLElement) => element.closest('[style*="--columns"]')
    expect(columns(howItWorks)).not.toBeNull()
    for (const name of ['Race probabilities', 'Qualifying prediction', 'Teammate battles']) {
      expect(columns(await screen.findByRole('region', { name }))).toBeNull()
    }
    expect(howItWorks.compareDocumentPosition(await screen.findByRole('region', { name: 'Race probabilities' }))).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    )
  })
})
