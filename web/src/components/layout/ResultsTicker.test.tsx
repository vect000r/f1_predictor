import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '../../test/render'
import ResultsTicker from './ResultsTicker'

const STATUS = { season: 2031 }

function schedule(completedRounds: number) {
  return {
    season: 2031,
    races: Array.from({ length: completedRounds + 1 }, (_, index) => ({
      round: index + 1,
      status: index < completedRounds ? 'completed' : 'upcoming',
    })),
  }
}

function detail(round: number) {
  const driver = { id: 'a', code: null, given_name: 'Test', family_name: `Winner${round}` }
  return { round, results: { race: [{ position: 1, driver }], qualifying: [], sprint: [] } }
}

describe('ResultsTicker', () => {
  it('shows the last three completed races and requests no others', async () => {
    renderWithProviders(<ResultsTicker />, {
      responses: {
        '/api/status': STATUS,
        '/api/seasons/2031/schedule': schedule(5),
        '/api/seasons/2031/races/5': detail(5),
        '/api/seasons/2031/races/4': detail(4),
        '/api/seasons/2031/races/3': detail(3),
      },
    })

    expect(await screen.findByText(/Race won by Test Winner3/)).toBeInTheDocument()
    expect(await screen.findByText(/Race won by Test Winner5/)).toBeInTheDocument()
    const detailRequests = vi
      .mocked(fetch)
      .mock.calls.filter(([path]) => String(path).includes('/races/'))
    expect(detailRequests).toHaveLength(3)
  })

  it('is hidden when no race has been completed', async () => {
    renderWithProviders(<ResultsTicker />, {
      responses: { '/api/status': STATUS, '/api/seasons/2031/schedule': schedule(0) },
    })

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))
    expect(screen.queryByRole('region')).not.toBeInTheDocument()
  })
})
