import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../../test/render'
import FactFigures from './FactFigures'

const STATUS = {
  phase: 'in_season',
  season: 2031,
  standings_season: 2031,
  latest_completed_round: 4,
  next_event: null,
  last_sync_at: '2031-05-01T10:00:00Z',
  last_sync_status: 'ok',
}

describe('FactFigures', () => {
  it('takes every figure from the API', async () => {
    renderWithProviders(<FactFigures />, {
      responses: {
        '/api/status': STATUS,
        '/api/seasons': { seasons: [{ year: 2031 }, { year: 2030 }] },
        '/api/seasons/2031/schedule': {
          season: 2031,
          races: [{ status: 'completed' }, { status: 'upcoming' }, { status: 'cancelled' }],
        },
      },
    })

    await waitFor(() => expect(screen.getAllByRole('term')).toHaveLength(4))
    const values = screen.getAllByRole('definition').map((value) => value.textContent)
    expect(values.slice(0, 3)).toEqual(['2', '2', '4'])
  })

  it('renders nothing without data', async () => {
    const { container } = renderWithProviders(<FactFigures />)

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))

    expect(container).toBeEmptyDOMElement()
  })
})
