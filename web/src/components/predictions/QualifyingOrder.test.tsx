import { screen, waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { QUALIFYING } from '../../test/predictions'
import { renderWithProviders } from '../../test/render'
import QualifyingOrder from './QualifyingOrder'

describe('QualifyingOrder', () => {
  it('lists pole and top ten chances', async () => {
    renderWithProviders(<QualifyingOrder />, {
      responses: { '/api/predictions/qualifying': QUALIFYING },
    })

    expect(await screen.findByRole('listitem')).toHaveTextContent('1AlderRed TeamPole55%Top 1099%')
  })

  it('is hidden when the prediction is unavailable', async () => {
    const { container } = renderWithProviders(<QualifyingOrder />, {
      responses: {
        '/api/predictions/qualifying': { ...QUALIFYING, state: 'unavailable', entries: [] },
      },
    })

    await waitFor(() => expect(fetch).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })
})
