import type { ChampionshipBacktest, RaceBacktest } from '../../api/types'
import PullQuote from '../editorial/PullQuote'
import Stat from '../motion/Stat'

const PERCENT = 100

function Percentage({ rate }: { rate: number }) {
  return (
    <b>
      <Stat value={Math.round(rate * PERCENT)} suffix="%" />
    </b>
  )
}

function Average({ value }: { value: number }) {
  return (
    <b>
      <Stat value={value} decimals={1} />
    </b>
  )
}

export function RaceAccuracyQuote({ backtest }: { backtest: RaceBacktest }) {
  return (
    <PullQuote>
      Race winner predicted correctly in <Percentage rate={backtest.winner_hit_rate} /> of past
      races, with an average miss of <Average value={backtest.mean_abs_position_error} /> positions.
    </PullQuote>
  )
}

export function ChampionshipAccuracyQuote({ backtest }: { backtest: ChampionshipBacktest }) {
  return (
    <PullQuote>
      Champion predicted correctly in <Percentage rate={backtest.champion_hit_rate} /> of past
      checks, with an average miss of <Average value={backtest.mean_abs_points_error} /> points.
    </PullQuote>
  )
}
