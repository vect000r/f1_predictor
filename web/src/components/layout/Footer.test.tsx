import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { AUTHOR_LINKS, DISCLAIMER, SITE_NAME } from '../../lib/site'
import { renderWithProviders } from '../../test/render'
import Footer from './Footer'

const DEFAULT_LINKEDIN = AUTHOR_LINKS.linkedin

describe('Footer', () => {
  afterEach(() => {
    AUTHOR_LINKS.linkedin = DEFAULT_LINKEDIN
  })

  it('mirrors the masthead with the wordmark and the same navigation', () => {
    renderWithProviders(<Footer />)

    expect(screen.getByRole('link', { name: SITE_NAME })).toHaveAttribute('href', '/')
    const nav = within(screen.getByRole('navigation', { name: 'Footer' }))
    expect(nav.getAllByRole('link').map((link) => link.getAttribute('href'))).toEqual([
      '/',
      '/schedule',
      '/standings',
      '/drivers',
      '/predictions',
      '/about',
    ])
  })

  it('links the author on GitHub in a new tab', () => {
    renderWithProviders(<Footer />)

    const link = screen.getByRole('link', { name: 'GitHub' })
    expect(link).toHaveAttribute('href', AUTHOR_LINKS.github)
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noreferrer')
  })

  it('leaves out LinkedIn while its address is empty', () => {
    AUTHOR_LINKS.linkedin = ''

    renderWithProviders(<Footer />)

    expect(screen.queryByRole('link', { name: 'LinkedIn' })).not.toBeInTheDocument()
  })

  it('links LinkedIn once its address is set', () => {
    AUTHOR_LINKS.linkedin = 'https://www.linkedin.com/in/example'

    renderWithProviders(<Footer />)

    expect(screen.getByRole('link', { name: 'LinkedIn' })).toHaveAttribute(
      'href',
      'https://www.linkedin.com/in/example',
    )
  })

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

  it('groups the links under pages, data and author headings', () => {
    renderWithProviders(<Footer />)

    const headings = screen.getAllByRole('heading', { level: 2 }).map((node) => node.textContent)
    expect(headings).toEqual(['Pages', 'Data', 'Author'])
  })
})
