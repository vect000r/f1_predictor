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

  it('shows the empty message', () => {
    render(<Empty message="No races yet" />)

    expect(screen.getByText('No races yet')).toBeInTheDocument()
  })
})
