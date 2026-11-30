import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '../test/render'
import SeasonSelect from './SeasonSelect'

const SEASONS = {
  seasons: [
    { year: 2032, rounds: 20, completed_rounds: 0 },
    { year: 2031, rounds: 22, completed_rounds: 22 },
  ],
}

describe('SeasonSelect', () => {
  it('lists the seasons from the API in a labelled select', async () => {
    renderWithProviders(<SeasonSelect value={2031} onChange={() => undefined} />, {
      responses: { '/api/seasons': SEASONS },
    })

    const select = screen.getByRole('combobox', { name: 'Season' })
    await screen.findByRole('option', { name: '2032' })

    expect(screen.getAllByRole('option').map((option) => option.textContent)).toEqual([
      '2032',
      '2031',
    ])
    expect(select).toHaveValue('2031')
  })

  it('reports the chosen season as a number', async () => {
    const onChange = vi.fn()
    renderWithProviders(<SeasonSelect value={2031} onChange={onChange} />, {
      responses: { '/api/seasons': SEASONS },
    })
    await screen.findByRole('option', { name: '2032' })

    await userEvent.selectOptions(screen.getByRole('combobox'), '2032')

    expect(onChange).toHaveBeenCalledWith(2032)
  })

  it('is disabled until the seasons have loaded', () => {
    renderWithProviders(<SeasonSelect value={undefined} onChange={() => undefined} />, {
      responses: { '/api/seasons': SEASONS },
    })

    expect(screen.getByRole('combobox')).toBeDisabled()
  })
})
