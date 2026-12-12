import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { DISCLAIMER, SITE_NAME } from '../lib/site'
import { renderWithProviders } from '../test/render'
import AboutPage from './AboutPage'

const PROJECTION_CAVEAT =
  'A driver who is missing from a completed race counts as 0 points for that race, so the ' +
  'average of a mid-season replacement driver is diluted and a driver who has left is still ' +
  'projected for the remaining races.'

describe('AboutPage', () => {
  it('renders every section', () => {
    renderWithProviders(<AboutPage />)

    for (const name of [
      'From results to predictions',
      'The race model',
      'The championship model',
      'Accuracy and limits',
      'Data and licences',
      'When the data refreshes',
      'Disclaimer',
    ]) {
      expect(screen.getByRole('heading', { level: 2, name })).toBeVisible()
    }
    expect(screen.getAllByRole('blockquote')).toHaveLength(2)
    expect(screen.getByRole('link', { name: 'Predictions page' })).toHaveAttribute(
      'href',
      '/predictions',
    )
  })

  it('shows the five method steps and no figures without data', () => {
    renderWithProviders(<AboutPage />)

    const method = screen.getByRole('list', { name: 'From results to predictions' })

    expect(method.querySelectorAll('li')).toHaveLength(5)
    expect(screen.queryByRole('term')).not.toBeInTheDocument()
  })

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
    expect(screen.getByText(/They are estimates, not certainties/)).toBeVisible()
    expect(screen.queryByText(/confidence percentage/)).toBeNull()
    expect(screen.getByText(/A machine-learning model learns from past results/)).toBeVisible()
    expect(screen.getByText(/If the model is unavailable/)).toBeVisible()
    expect(screen.getByText(/ends up on top is their title chance/)).toBeVisible()
    expect(screen.queryByText(/in the works/)).toBeNull()
  })

  it('measures the race prediction on past races using only earlier data', () => {
    renderWithProviders(<AboutPage />)

    const paragraph = screen.getByText(/The error of the simpler method is measured on past races/)

    expect(paragraph).toHaveTextContent(/using only the data from before it/)
  })

  it('measures the championship projection only on complete seasons', () => {
    renderWithProviders(<AboutPage />)

    const paragraph = screen.getByText(/The error of the simpler method is measured only on complete seasons/)

    expect(paragraph).toHaveTextContent(/compared with the final standings/)
    expect(paragraph).toHaveTextContent(/no championship error is shown/)
    expect(paragraph.textContent).not.toMatch(/race by race/i)
    expect(paragraph.textContent).not.toMatch(/prior data/i)
  })

  it('describes the calendar check, the session checks and the corrections', () => {
    renderWithProviders(<AboutPage />)

    const paragraph = screen.getByText(/The calendar is checked daily during the season/)

    expect(paragraph).toHaveTextContent(/weekly in the off-season/)
    expect(paragraph).toHaveTextContent(/every hour around each session/)
    expect(paragraph).toHaveTextContent(/one hour and three hours after it ends/)
    expect(paragraph).toHaveTextContent(/corrections such as penalties/)
    expect(paragraph).toHaveTextContent(/re-synced weekly/)
  })

  it('names no year in the methods and refresh text', () => {
    renderWithProviders(<AboutPage />)

    for (const name of ['The race model', 'The championship model', 'When the data refreshes']) {
      const section = screen.getByRole('heading', { name }).closest('section')

      expect(section?.textContent).not.toMatch(/\b(19|20)\d{2}\b/)
    }
  })
})
