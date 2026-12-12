import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { stubReducedMotion } from '../../test/motion'
import Headline from './Headline'
import Reveal from './Reveal'
import Stat from './Stat'
import Ticker from './Ticker'

describe('motion wrappers with reduced motion', () => {
  beforeEach(() => {
    stubReducedMotion(true)
  })

  it('renders revealed content as a plain element', () => {
    render(
      <Reveal delay={0.2} className="section">
        Standings
      </Reveal>,
    )

    const content = screen.getByText('Standings')

    expect(content).toHaveClass('section')
    expect(content).not.toHaveAttribute('style')
  })

  it('renders ticker items once in a wrapped row', () => {
    render(
      <Ticker>
        <span>Result</span>
      </Ticker>,
    )

    expect(screen.getAllByText('Result')).toHaveLength(1)
    expect(screen.getByText('Result').parentElement).toHaveClass('flex-wrap')
  })

  it('renders the headline and its emphasis as static text', () => {
    render(<Headline emphasis="with time to spare.">A title settled</Headline>)

    const heading = screen.getByRole('heading', {
      level: 1,
      name: 'A title settled with time to spare.',
    })

    expect(heading).toHaveTextContent('A title settled with time to spare.')
    expect(heading.querySelector('em')).toHaveTextContent('with time to spare.')
  })

  it('renders the final number with its formatting', () => {
    render(<Stat value={1234.5} decimals={1} prefix="+" suffix=" pts" />)

    expect(screen.getByText('+1,234.5 pts')).toBeVisible()
  })
})

describe('motion wrappers with motion allowed', () => {
  beforeEach(() => {
    stubReducedMotion(false)
    vi.stubGlobal(
      'IntersectionObserver',
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    )
  })

  it('repeats ticker items visually but exposes them once to screen readers', () => {
    const { container } = render(
      <Ticker>
        <span>Result</span>
      </Ticker>,
    )

    expect(screen.getAllByText('Result')).toHaveLength(4)
    expect(container.querySelector('[aria-hidden="true"]')?.textContent).toBe('ResultResultResult')
  })

  it('keeps the headline name while animating', () => {
    render(<Headline>A title settled</Headline>)

    expect(screen.getByRole('heading', { name: 'A title settled' })).toBeInTheDocument()
  })

  it('reveals content and shows the real value before the number ticker runs', () => {
    render(
      <Reveal>
        <Stat value={42} />
      </Reveal>,
    )

    expect(screen.getByText('42')).toBeInTheDocument()
  })
})
