import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ChampionshipPredictionEntry } from '../../api/types'
import ProjectionBars from './ProjectionBars'

function entry(position: number, current: number, projected: number): ChampionshipPredictionEntry {
  return {
    projected_position: position,
    current_points: current,
    projected_points: projected,
    points_per_race: 1,
    driver: { id: `d${position}`, code: null, given_name: 'Given', family_name: `F${position}` },
  }
}

function bars(kind: 'current' | 'projected') {
  const list = screen.getByRole('list', { name: 'Championship order' })
  return [...list.querySelectorAll<HTMLElement>(`[data-bar="${kind}"]`)]
}

describe('ProjectionBars', () => {
  it('draws bar widths in proportion on a shared scale', () => {
    render(<ProjectionBars entries={[entry(1, 100, 400), entry(2, 50, 200)]} isFinal={false} />)

    expect(bars('current').map((bar) => bar.style.width)).toEqual(['25%', '12.5%'])
    expect(bars('projected').map((bar) => [bar.style.left, bar.style.width])).toEqual([
      ['25%', '75%'],
      ['12.5%', '37.5%'],
    ])
    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent(
      '1Given F1100.0 now400.0 projected',
    )
  })

  it('shows final points only once the season is over', () => {
    render(<ProjectionBars entries={[entry(1, 400, 400), entry(2, 200, 200)]} isFinal />)

    expect(bars('current').map((bar) => bar.style.width)).toEqual(['100%', '50%'])
    expect(bars('projected')).toHaveLength(0)
    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent('1Given F1400.0 points')
    expect(screen.queryByText(/now|projected/)).toBeNull()
  })

  it('shows ten drivers until asked for all of them', async () => {
    const entries = Array.from({ length: 12 }, (_, index) => entry(index + 1, 1, 100 - index))
    render(<ProjectionBars entries={entries} isFinal={false} />)

    expect(screen.getAllByRole('listitem')).toHaveLength(10)

    await userEvent.click(screen.getByRole('button', { name: 'Show all drivers' }))

    expect(screen.getAllByRole('listitem')).toHaveLength(12)
  })

  it('offers no toggle for ten drivers or fewer', () => {
    render(<ProjectionBars entries={[entry(1, 1, 2)]} isFinal={false} />)

    expect(screen.queryByRole('button')).toBeNull()
  })
})
