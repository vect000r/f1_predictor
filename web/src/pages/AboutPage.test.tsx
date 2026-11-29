import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SITE_NAME } from '../lib/site'
import { renderWithProviders } from '../test/render'
import AboutPage from './AboutPage'

const DISCLAIMER =
  'This is an unofficial project and is not associated in any way with the Formula 1 companies. ' +
  'F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks ' +
  'are trade marks of Formula One Licensing B.V.'
const PROJECTION_CAVEAT =
  'A driver who is missing from a completed race counts as 0 points for that race, so the ' +
  'average of a mid-season replacement driver is diluted and a driver who has left is still ' +
  'projected for the remaining races.'

describe('AboutPage', () => {
  it('uses the site name in its heading', () => {
    renderWithProviders(<AboutPage />)

    expect(screen.getByRole('heading', { level: 1, name: `About ${SITE_NAME}` })).toBeVisible()
  })

  it('shows the disclaimer as visible text', () => {
    renderWithProviders(<AboutPage />)

    expect(screen.getByText(DISCLAIMER)).toBeVisible()
  })

  it('states the projection caveat for missing drivers', () => {
    renderWithProviders(<AboutPage />)

    expect(screen.getByText(PROJECTION_CAVEAT)).toBeVisible()
  })

  it('links the data sources, the licence and the repository', () => {
    renderWithProviders(<AboutPage />)

    const expected = [
      ['Jolpica-F1', 'https://github.com/jolpica/jolpica-f1'],
      ['CC BY-NC-SA 4.0', 'https://creativecommons.org/licenses/by-nc-sa/4.0/'],
      ['OpenF1', 'https://openf1.org'],
      ['GitHub', 'https://github.com/vect000r/f1_predictor'],
    ]
    for (const [name, href] of expected) {
      const link = screen.getByRole('link', { name })
      expect(link).toHaveAttribute('href', href)
      expect(link).toHaveAttribute('rel', 'noreferrer')
    }
  })

  it('states the code and data licences', () => {
    renderWithProviders(<AboutPage />)

    expect(screen.getByText(/code is released under the MIT licence/)).toBeVisible()
    expect(screen.getByText(/Data files in the repository are under CC BY-NC-SA 4.0/)).toBeVisible()
  })

  it('explains the methods honestly', () => {
    renderWithProviders(<AboutPage />)

    expect(screen.getByText(/the predicted finishing order is the qualifying order/)).toBeVisible()
    expect(screen.getByText(/Each method is backtested/)).toBeVisible()
    expect(screen.getByText(/No confidence scores are shown/)).toBeVisible()
    expect(screen.getByText(/The server checks every hour/)).toBeVisible()
  })
})
