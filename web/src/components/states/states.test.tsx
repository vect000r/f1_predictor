import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import Empty from './Empty'
import ErrorMessage from './ErrorMessage'
import Loading from './Loading'

describe('state components', () => {
  it('announces loading as a status', () => {
    render(<Loading />)

    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it('shows an error as an alert with a default or a custom message', () => {
    const { rerender } = render(<ErrorMessage />)
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong')

    rerender(<ErrorMessage message="Season not found" />)
    expect(screen.getByRole('alert')).toHaveTextContent('Season not found')
  })

  it('shows error text in pennred and never in jasper', () => {
    render(<ErrorMessage />)

    const alert = screen.getByRole('alert')

    expect(alert).toHaveClass('text-pennred')
    expect(alert.className).not.toContain('jasper')
  })

  it('shows the empty message', () => {
    render(<Empty message="No races yet" />)

    expect(screen.getByText('No races yet')).toBeInTheDocument()
  })
})
