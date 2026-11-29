import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { ChampionshipBacktest, RaceBacktest } from '../../api/types'
import BacktestSummary from './BacktestSummary'

const RACE_BACKTEST: RaceBacktest = {
  races: 5,
  mean_abs_position_error: 2.34,
  spearman_mean: 0.612,
  winner_hit_rate: 0.6,
  podium_overlap: 0.5,
}

const CHAMPIONSHIP_BACKTEST: ChampionshipBacktest = {
  checkpoints: 12,
  mean_abs_points_error: 14.26,
  mean_abs_position_error: 1.84,
  champion_hit_rate: 0.75,
}

const UNAVAILABLE = 'Error measurement becomes available once enough races are complete.'

describe('BacktestSummary', () => {
  it('describes the race backtest in plain language', () => {
    render(<BacktestSummary kind="race" backtest={RACE_BACKTEST} />)

    expect(
      screen.getByText(
        'Tested on 5 past races: on average 2.3 positions off per driver; winner right in 60%; ' +
          '1.5 of 3 podium places right on average; rank correlation 0.61.',
      ),
    ).toBeVisible()
  })

  it('leaves out the rank correlation when spearman_mean is null', () => {
    render(<BacktestSummary kind="race" backtest={{ ...RACE_BACKTEST, spearman_mean: null }} />)

    const text = screen.getByText(/^Tested on 5 past races/).textContent

    expect(text).toMatch(/podium places right on average\.$/)
    expect(text).not.toMatch(/rank correlation|null/)
  })

  it('shows a rank correlation of zero instead of treating it as missing', () => {
    render(<BacktestSummary kind="race" backtest={{ ...RACE_BACKTEST, spearman_mean: 0 }} />)

    expect(screen.getByText(/rank correlation 0\.00\.$/)).toBeVisible()
  })

  it('uses the singular for a single race', () => {
    render(<BacktestSummary kind="race" backtest={{ ...RACE_BACKTEST, races: 1 }} />)

    expect(screen.getByText(/^Tested on 1 past race:/)).toBeVisible()
  })

  it('describes the championship backtest in plain language', () => {
    render(<BacktestSummary kind="championship" backtest={CHAMPIONSHIP_BACKTEST} />)

    expect(
      screen.getByText(
        'Tested at 12 points in past seasons: on average 14.3 points and 1.8 places off; ' +
          'champion right in 75%.',
      ),
    ).toBeVisible()
  })

  it.each(['race', 'championship'] as const)('falls back when the %s backtest is null', (kind) => {
    render(<BacktestSummary kind={kind} backtest={null} />)

    expect(screen.getByText(UNAVAILABLE)).toBeVisible()
  })
})
