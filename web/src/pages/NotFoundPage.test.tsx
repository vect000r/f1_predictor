import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithProviders } from '../test/render'
import NotFoundPage from './NotFoundPage'

describe('NotFoundPage', () => {
  it('shows the error heading and a link home', () => {
    renderWithProviders(<NotFoundPage />)

    expect(screen.getByRole('heading', { level: 1, name: 'Page not found' })).toBeVisible()
    expect(screen.getByText('Error 404')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Back to the home page' })).toHaveAttribute('href', '/')
  })
})
