import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { RaceStatus } from '../api/types'
import RaceStatusBadge from './RaceStatusBadge'

describe('RaceStatusBadge', () => {
  it.each<[RaceStatus, string]>([
    ['upcoming', 'Upcoming'],
    ['in_progress', 'In progress'],
    ['completed', 'Completed'],
    ['cancelled', 'Cancelled'],
  ])('shows the label for %s as text', (status, label) => {
    render(<RaceStatusBadge status={status} />)

    expect(screen.getByText(label)).toBeVisible()
  })

  it('strikes through only the cancelled state', () => {
    const { rerender } = render(<RaceStatusBadge status="cancelled" />)
    expect(screen.getByText('Cancelled')).toHaveClass('line-through')

    rerender(<RaceStatusBadge status="completed" />)
    expect(screen.getByText('Completed')).not.toHaveClass('line-through')
  })
})
