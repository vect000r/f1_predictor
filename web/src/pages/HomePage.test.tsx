import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../test/render'
import HomePage from './HomePage'

const STATUS = {
  phase: 'in_season',
  season: 2031,
  standings_season: 2031,
  latest_completed_round: 4,
  next_event: null,
  last_sync_at: null,
  last_sync_status: null,
}

describe('HomePage', () => {
  it('shows the heading and the phase banner', async () => {
    renderWithProviders(<HomePage />, { responses: { '/api/status': STATUS } })

    expect(screen.getByRole('heading', { level: 1, name: 'Home' })).toBeVisible()
    expect(await screen.findByText('2031 season · after round 4')).toBeVisible()
  })

  it('keeps the page when the status fails to load', async () => {
    renderWithProviders(<HomePage />, {
      responses: { '/api/status': { status: 422, body: { detail: [] } } },
    })

    expect((await screen.findAllByRole('alert')).length).toBeGreaterThan(0)
    expect(screen.getByRole('heading', { level: 1, name: 'Home' })).toBeVisible()
  })

  describe('previews', () => {
    function driver(family: string) {
      return { id: family, code: null, given_name: 'Test', family_name: family }
    }

    const NAMES = ['One', 'Two', 'Three', 'Four', 'Five', 'Six']
    const STANDINGS = {
      season: 2031,
      round: 4,
      standings: NAMES.map((family, index) => ({
        position: index + 1,
        driver: driver(family),
        constructor: null,
        points: 100 - index,
        wins: 0,
      })),
    }
    const PREDICTION = {
      season: 2031,
      round: 5,
      race_name: 'Test Grand Prix',
      state: 'upcoming',
      unavailable_reason: null,
      basis: 'qualifying',
      entries: NAMES.map((family, index) => ({
        predicted_position: index + 1,
        driver: driver(family),
        constructor: null,
        actual_position: null,
      })),
      backtest: null,
    }

    function renderHome(responses: Record<string, unknown>) {
      renderWithProviders(<HomePage />, {
        responses: { '/api/status': STATUS, ...responses },
      })
    }

    it('shows the top five standings with a link to the full table', async () => {
      renderHome({ '/api/seasons/2031/standings/drivers': STANDINGS })

      const list = within(await screen.findByRole('region', { name: 'Driver standings' }))
      expect(await list.findAllByRole('listitem')).toHaveLength(5)
      expect(list.queryByText('Test Six')).not.toBeInTheDocument()
      expect(list.getByRole('link', { name: 'Full standings' })).toHaveAttribute('href', '/standings')
    })

    it('shows the top three predicted drivers with the basis label', async () => {
      renderHome({ '/api/predictions/race': PREDICTION })

      const section = within(await screen.findByRole('region', { name: /Race prediction/ }))
      expect(await section.findByText('from qualifying')).toBeVisible()
      expect(section.getAllByRole('listitem')).toHaveLength(3)
      expect(section.getByRole('link', { name: 'All predictions' })).toHaveAttribute(
        'href',
        '/predictions',
      )
    })

    it('labels a form-based prediction and explains an unavailable one', async () => {
      const { unmount } = renderWithProviders(<HomePage />, {
        responses: { '/api/status': STATUS, '/api/predictions/race': { ...PREDICTION, basis: 'form' } },
      })
      expect(await screen.findByText('from recent form')).toBeVisible()
      unmount()

      renderHome({
        '/api/predictions/race': {
          ...PREDICTION,
          state: 'unavailable',
          unavailable_reason: 'insufficient_data',
          basis: null,
          entries: [],
        },
      })
      expect(await screen.findByText('Not enough data to predict this race yet.')).toBeVisible()
    })

    it('keeps the other sections when one section fails', async () => {
      renderHome({ '/api/predictions/race': PREDICTION })

      const standings = within(await screen.findByRole('region', { name: 'Driver standings' }))
      expect(await standings.findByRole('alert')).toBeVisible()
      expect(await screen.findByText('from qualifying')).toBeVisible()
    })
  })
})
