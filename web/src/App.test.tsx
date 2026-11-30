import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'
import { SITE_NAME } from './lib/site'
import { renderWithProviders } from './test/render'

const routes = [
  ['/', 'Home'],
  ['/schedule', 'Schedule'],
  ['/races/2031/4', 'Race not found'],
  ['/standings', 'Standings'],
  ['/drivers', 'Drivers'],
  ['/drivers/some_driver', 'Driver'],
  ['/predictions', 'Predictions'],
  ['/about', `About ${SITE_NAME}`],
  ['/no/such/page', 'Page not found'],
]

describe('App', () => {
  it.each(routes)('renders the page heading for %s', async (route, heading) => {
    renderWithProviders(<App />, { route })

    expect(await screen.findByRole('heading', { level: 1, name: heading })).toBeInTheDocument()
  })

  it('shows the site name in the header as a link to the home page', () => {
    renderWithProviders(<App />, { route: '/schedule' })

    expect(screen.getByRole('link', { name: SITE_NAME })).toHaveAttribute('href', '/')
  })

  it('lists the main navigation and marks the current page', () => {
    renderWithProviders(<App />, { route: '/schedule' })

    const nav = screen.getByRole('navigation', { name: 'Main' })

    expect(nav.querySelectorAll('a')).toHaveLength(5)
    expect(screen.getByRole('link', { name: 'Schedule' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Drivers' })).not.toHaveAttribute('aria-current')
  })

  it('styles the active link white with a caramel underline and the others silver', () => {
    renderWithProviders(<App />, { route: '/schedule' })

    const active = screen.getByRole('link', { name: 'Schedule' })
    const inactive = screen.getByRole('link', { name: 'Drivers' })

    expect(active).toHaveClass('text-white', 'underline', 'decoration-caramel')
    expect(inactive).toHaveClass('text-silver')
    expect(inactive).not.toHaveClass('underline')
  })

  it('shows the footer on every page', () => {
    renderWithProviders(<App />, { route: '/standings' })

    expect(screen.getByRole('contentinfo')).toBeInTheDocument()
  })
})
