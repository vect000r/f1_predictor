import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ChampionshipAccuracyQuote, RaceAccuracyQuote } from './AccuracyQuote'

describe('accuracy quotes', () => {
  it('quotes the race winner hit rate and the position error', () => {
    render(
      <RaceAccuracyQuote
        backtest={{
          races: 5,
          mean_abs_position_error: 2.34,
          spearman_mean: null,
          winner_hit_rate: 0.6,
          podium_overlap: 0.5,
        }}
      />,
    )

    expect(screen.getByRole('blockquote')).toHaveTextContent(
      'Race winner predicted correctly in 60% of past races, with an average miss of 2.3 positions.',
    )
  })

  it('quotes the champion hit rate and the points error', () => {
    render(
      <ChampionshipAccuracyQuote
        backtest={{
          checkpoints: 12,
          mean_abs_points_error: 14.26,
          mean_abs_position_error: 1.84,
          champion_hit_rate: 0.75,
        }}
      />,
    )

    expect(screen.getByRole('blockquote')).toHaveTextContent(
      'Champion predicted correctly in 75% of past checks, with an average miss of 14.3 points.',
    )
  })
})
