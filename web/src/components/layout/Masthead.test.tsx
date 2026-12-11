import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SITE_NAME } from '../../lib/site'
import { renderWithProviders } from '../../test/render'
import Masthead from './Masthead'

describe('Masthead', () => {
  it('links the wordmark to the home page', () => {
    renderWithProviders(<Masthead />, { route: '/schedule' })

    expect(screen.getByRole('link', { name: SITE_NAME })).toHaveAttribute('href', '/')
  })

  it('marks only the current page with a caramel underline', () => {
    renderWithProviders(<Masthead />, { route: '/schedule' })

    const active = screen.getByRole('link', { name: 'Schedule' })

    expect(active).toHaveAttribute('aria-current', 'page')
    expect(active).toHaveClass('border-caramel', 'font-semibold')
    for (const name of ['Overview', 'Drivers']) {
      expect(screen.getByRole('link', { name })).not.toHaveAttribute('aria-current')
      expect(screen.getByRole('link', { name })).not.toHaveClass('border-caramel')
    }
  })

  it('marks Overview on the home page', () => {
    renderWithProviders(<Masthead />)

    expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  })
})
