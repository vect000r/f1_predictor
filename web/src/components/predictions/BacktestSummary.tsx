import type { ChampionshipBacktest, RaceBacktest } from '../../api/types'

const PODIUM_PLACES = 3
const PERCENT = 100
const UNAVAILABLE_TEXT = 'Error measurement becomes available once enough races are complete.'

type BacktestSummaryProps =
  | { kind: 'race'; backtest: RaceBacktest | null }
  | { kind: 'championship'; backtest: ChampionshipBacktest | null }

function plural(count: number, noun: string): string {
  return count === 1 ? noun : `${noun}s`
}

function percent(rate: number): string {
  return `${Math.round(rate * PERCENT)}%`
}

function oneDecimal(value: number): string {
  return value.toFixed(1)
}

function describeRace(backtest: RaceBacktest): string {
  const rankCorrelation =
    backtest.spearman_mean === null
      ? ''
      : `; rank correlation ${backtest.spearman_mean.toFixed(2)}`
  return (
    `Tested on ${backtest.races} past ${plural(backtest.races, 'race')}: ` +
    `on average ${oneDecimal(backtest.mean_abs_position_error)} positions off per driver; ` +
    `winner right in ${percent(backtest.winner_hit_rate)}; ` +
    `${oneDecimal(backtest.podium_overlap * PODIUM_PLACES)} of ${PODIUM_PLACES} podium places ` +
    `right on average${rankCorrelation}.`
  )
}

function describeChampionship(backtest: ChampionshipBacktest): string {
  return (
    `Tested at ${backtest.checkpoints} ${plural(backtest.checkpoints, 'point')} in past seasons: ` +
    `on average ${oneDecimal(backtest.mean_abs_points_error)} points and ` +
    `${oneDecimal(backtest.mean_abs_position_error)} places off; ` +
    `champion right in ${percent(backtest.champion_hit_rate)}.`
  )
}

function describe(props: BacktestSummaryProps): string {
  if (props.kind === 'race') {
    return props.backtest ? describeRace(props.backtest) : UNAVAILABLE_TEXT
  }
  return props.backtest ? describeChampionship(props.backtest) : UNAVAILABLE_TEXT
}

export default function BacktestSummary(props: BacktestSummaryProps) {
  return <p>{describe(props)}</p>
}
