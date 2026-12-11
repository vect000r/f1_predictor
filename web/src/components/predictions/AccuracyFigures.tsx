import type { ReactNode } from 'react'
import type { Calibration, ChampionshipBacktest, RaceBacktest } from '../../api/types'
import SectionTitle from '../editorial/SectionTitle'
import Stat from '../motion/Stat'
import { RaceAccuracyQuote } from './AccuracyQuote'

const PERCENT = 100
const PODIUM_PLACES = 3
const BRIER_DECIMALS = 3

function plural(count: number, noun: string): string {
  return count === 1 ? noun : `${noun}s`
}

interface FigureProps {
  caption: string
  size: string
  children: ReactNode
}

function Figure({ caption, size, children }: FigureProps) {
  return (
    <div className="flex flex-col-reverse justify-end">
      <dt className="mt-2 text-[11px] font-semibold uppercase tracking-[0.2em]">{caption}</dt>
      <dd className={`font-display font-black leading-none text-pennred ${size}`}>{children}</dd>
    </div>
  )
}

function RaceFigures({ backtest }: { backtest: RaceBacktest }) {
  const size = 'text-[56px] md:text-[72px]'
  return (
    <div className="space-y-4">
      <p>
        Tested on {backtest.races} past {plural(backtest.races, 'race')}.
      </p>
      <dl aria-label="Race accuracy" className="grid grid-cols-1 gap-6 sm:grid-cols-3">
        <Figure caption="Winner predicted correctly" size={size}>
          <Stat value={Math.round(backtest.winner_hit_rate * PERCENT)} suffix="%" />
        </Figure>
        <Figure caption={`Podium places right, out of ${PODIUM_PLACES}`} size={size}>
          <Stat value={backtest.podium_overlap * PODIUM_PLACES} decimals={1} />
        </Figure>
        <Figure caption="Average miss in positions" size={size}>
          <Stat value={backtest.mean_abs_position_error} decimals={1} />
        </Figure>
      </dl>
      <RaceAccuracyQuote backtest={backtest} />
    </div>
  )
}

function ChampionshipFigures({ backtest }: { backtest: ChampionshipBacktest }) {
  const size = 'text-[40px]'
  return (
    <div className="space-y-4 border-t border-jet pt-4">
      <p>
        Championship projection, tested at {backtest.checkpoints}{' '}
        {plural(backtest.checkpoints, 'point')} in past seasons.
      </p>
      <dl aria-label="Championship accuracy" className="grid grid-cols-1 gap-6 sm:grid-cols-3">
        <Figure caption="Champion predicted correctly" size={size}>
          <Stat value={Math.round(backtest.champion_hit_rate * PERCENT)} suffix="%" />
        </Figure>
        <Figure caption="Average miss in points" size={size}>
          <Stat value={backtest.mean_abs_points_error} decimals={1} />
        </Figure>
      </dl>
    </div>
  )
}

function CalibrationFigures({ calibration }: { calibration: Calibration }) {
  return (
    <div className="space-y-4 border-t border-jet pt-4">
      <p>
        Probabilities checked on {calibration.races} past {plural(calibration.races, 'race')}.
      </p>
      <dl aria-label="Probability accuracy">
        <Figure caption="Brier score for the winner (0 is perfect)" size="text-[40px]">
          <Stat value={calibration.brier_win} decimals={BRIER_DECIMALS} />
        </Figure>
      </dl>
    </div>
  )
}

interface AccuracyFiguresProps {
  race: RaceBacktest | null
  championship: ChampionshipBacktest | null
  calibration?: Calibration | null
}

export default function AccuracyFigures({ race, championship, calibration }: AccuracyFiguresProps) {
  if (!race && !championship && !calibration) return null
  return (
    <section aria-label="Accuracy" className="space-y-6">
      <SectionTitle>How accurate it has been</SectionTitle>
      {race && <RaceFigures backtest={race} />}
      {calibration && <CalibrationFigures calibration={calibration} />}
      {championship && <ChampionshipFigures backtest={championship} />}
    </section>
  )
}
