import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import BigNumeral from './BigNumeral'
import EditorialTable from './EditorialTable'
import Kicker from './Kicker'
import Lede from './Lede'
import PullQuote from './PullQuote'
import RankedList from './RankedList'
import RuledColumns from './RuledColumns'
import SectionTitle from './SectionTitle'

describe('editorial primitives', () => {
  it('renders the kicker and lede as text', () => {
    render(
      <>
        <Kicker>The championship</Kicker>
        <Lede>A short summary.</Lede>
      </>,
    )

    expect(screen.getByText('The championship')).toHaveClass('uppercase', 'text-pennred')
    expect(screen.getByText('A short summary.')).toHaveClass('font-display')
  })

  it('renders a section title as a level 2 heading with an id', () => {
    render(<SectionTitle id="drivers">Drivers</SectionTitle>)

    expect(screen.getByRole('heading', { level: 2, name: 'Drivers' })).toHaveAttribute(
      'id',
      'drivers',
    )
  })

  it('links ranked rows only when a target is given', () => {
    render(
      <MemoryRouter>
        <RankedList
          items={[
            { key: 'a', rank: 1, label: 'First', value: 30, to: '/drivers/a' },
            { key: 'b', rank: 2, label: 'Second' },
          ]}
        />
      </MemoryRouter>,
    )

    expect(screen.getAllByRole('listitem').map((row) => row.textContent)).toEqual([
      '1First30',
      '2Second',
    ])
    expect(screen.getByRole('link')).toHaveAttribute('href', '/drivers/a')
    expect(screen.getAllByRole('link')).toHaveLength(1)
  })

  it('passes the column fractions to the grid', () => {
    const { container } = render(
      <RuledColumns template="1.4fr 1fr">
        <div>Left</div>
        <div>Right</div>
      </RuledColumns>,
    )

    expect((container.firstChild as HTMLElement).style.getPropertyValue('--columns')).toBe(
      '1.4fr 1fr',
    )
  })

  it('shows the big numeral with an optional prefix', () => {
    const { container, rerender } = render(<BigNumeral prefix="P">1</BigNumeral>)
    expect(container).toHaveTextContent('P1')

    rerender(<BigNumeral>7</BigNumeral>)
    expect(container.querySelector('small')).toBeNull()
  })

  it('renders the pull quote as a blockquote', () => {
    render(
      <PullQuote>
        Called in <b>some</b> rounds.
      </PullQuote>,
    )

    expect(screen.getByRole('blockquote')).toHaveTextContent('Called in some rounds.')
  })

  it('labels the table and lets it scroll sideways', () => {
    render(
      <EditorialTable label="Results">
        <tbody>
          <tr>
            <td>Row</td>
          </tr>
        </tbody>
      </EditorialTable>,
    )

    expect(screen.getByRole('table', { name: 'Results' }).parentElement).toHaveClass(
      'overflow-x-auto',
    )
  })
})
