import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { RaceAccuracyQuote } from './AccuracyQuote'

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
})
