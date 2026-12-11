import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import AccuracyFigures from './AccuracyFigures'

const RACE = {
  races: 5,
  mean_abs_position_error: 2.34,
  spearman_mean: null,
  winner_hit_rate: 0.6,
  podium_overlap: 0.5,
}

const CHAMPIONSHIP = {
  checkpoints: 1,
  mean_abs_points_error: 14.26,
  mean_abs_position_error: 1.84,
  champion_hit_rate: 0.75,
}

function figures(label: string) {
  return within(screen.getByLabelText(label))
    .getAllByRole('definition')
    .map((figure) => figure.textContent)
}

describe('AccuracyFigures', () => {
  it('shows the three race figures with a matching pull quote', () => {
    render(<AccuracyFigures race={RACE} championship={null} />)

    expect(figures('Race accuracy')).toEqual(['60%', '1.5', '2.3'])
    expect(screen.getByText('Tested on 5 past races.')).toBeVisible()
    expect(screen.getByRole('blockquote')).toHaveTextContent(
      'Race winner predicted correctly in 60% of past races, with an average miss of 2.3 positions.',
    )
    expect(screen.queryByLabelText('Championship accuracy')).toBeNull()
  })

  it('shows the championship figures without the race ones', () => {
    render(<AccuracyFigures race={null} championship={CHAMPIONSHIP} />)

    expect(figures('Championship accuracy')).toEqual(['75%', '14.3'])
    expect(
      screen.getByText('Championship projection, tested at 1 point in past seasons.'),
    ).toBeVisible()
    expect(screen.queryByLabelText('Race accuracy')).toBeNull()
    expect(screen.queryByRole('blockquote')).toBeNull()
  })

  it('shows how the probabilities have been checked', () => {
    const calibration = { brier_win: 0.0412, brier_podium: 0.09, log_loss_win: 0.15, races: 40 }
    render(<AccuracyFigures race={null} championship={null} calibration={calibration} />)

    expect(screen.getByText('Probabilities checked on 40 past races.')).toBeVisible()
    expect(figures('Probability accuracy')).toEqual([expect.stringMatching(/^0/)])
  })

  it('renders nothing without any backtest', () => {
    const { container } = render(<AccuracyFigures race={null} championship={null} />)

    expect(container).toBeEmptyDOMElement()
  })
})
