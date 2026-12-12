import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { CONSTRUCTORS } from '../../test/predictions'
import ConstructorsOdds from './ConstructorsOdds'

describe('ConstructorsOdds', () => {
  it('orders teams by title chance with their likely points range', () => {
    render(<ConstructorsOdds constructors={CONSTRUCTORS} isFinal={false} />)

    const [first, second] = screen.getAllByRole('listitem')
    expect(first).toHaveTextContent('Red Team8 in 10 simulations end on 350–450 points80%')
    expect(second).toHaveTextContent('Blue Team8 in 10 simulations end on 150–250 points20%')
  })

  it('shows the points scored once the season is over', () => {
    render(<ConstructorsOdds constructors={CONSTRUCTORS} isFinal />)

    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent('90 points')
    expect(screen.queryByText(/simulations/)).toBeNull()
  })

  it('renders nothing without a model', () => {
    const { container } = render(<ConstructorsOdds constructors={[]} isFinal={false} />)

    expect(container).toBeEmptyDOMElement()
  })
})
