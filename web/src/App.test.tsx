import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'
import { SITE_NAME } from './lib/site'

describe('App', () => {
  it('renders the site name as the heading', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: SITE_NAME })).toBeInTheDocument()
  })
})
