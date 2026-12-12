import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { TEAMMATES } from '../../test/predictions'
import { renderWithProviders } from '../../test/render'
import TeammateBattles from './TeammateBattles'

describe('TeammateBattles', () => {
  it('splits the bar at the first driver’s chance and shows both records', async () => {
    renderWithProviders(<TeammateBattles />, {
      responses: { '/api/predictions/teammates': TEAMMATES },
    })

    const row = await screen.findByRole('listitem')
    expect(row).toHaveTextContent('Race 64% to 36% · Qualifying 58% to 42% · This season 7–3')
    expect(row.querySelector<HTMLElement>('[data-bar="split"]')?.style.width).toBe('64%')
  })
})
