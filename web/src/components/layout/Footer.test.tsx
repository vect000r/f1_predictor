import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../../test/render'
import Footer from './Footer'

const DISCLAIMER =
  'This is an unofficial project and is not associated in any way with the Formula 1 companies. ' +
  'F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks ' +
  'are trade marks of Formula One Licensing B.V.'

describe('Footer', () => {
  it('links both data sources and the licence with rel=noreferrer', () => {
    renderWithProviders(<Footer />)

    const expected = [
      ['Jolpica-F1', 'https://github.com/jolpica/jolpica-f1'],
      ['CC BY-NC-SA 4.0', 'https://creativecommons.org/licenses/by-nc-sa/4.0/'],
      ['OpenF1', 'https://openf1.org'],
    ]
    for (const [name, href] of expected) {
      const link = screen.getByRole('link', { name })
      expect(link).toHaveAttribute('href', href)
      expect(link).toHaveAttribute('rel', 'noreferrer')
    }
  })

  it('shows the disclaimer as visible text', () => {
    renderWithProviders(<Footer />)

    expect(screen.getByText(DISCLAIMER)).toBeVisible()
  })

  it('links to the about page', () => {
    renderWithProviders(<Footer />)

    expect(screen.getByRole('link', { name: 'About this site' })).toHaveAttribute('href', '/about')
  })
})
