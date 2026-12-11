import { useChampionshipPrediction, useRacePrediction } from '../api/queries'
import type { RacePredictionResponse } from '../api/types'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import RuledColumns from '../components/editorial/RuledColumns'
import Reveal from '../components/motion/Reveal'
import AccuracyFigures from '../components/predictions/AccuracyFigures'
import ChampionshipPanel from '../components/predictions/ChampionshipPanel'
import HowItWorks from '../components/predictions/HowItWorks'
import RacePredictionPanel from '../components/predictions/RacePredictionPanel'

const STAGGER_SECONDS = 0.2
const BASIS_TEXT = {
  qualifying: 'the qualifying order',
  form: 'recent form (average finishing position over recent races)',
} as const
const UNAVAILABLE_TEXT = {
  no_races: 'No race data yet.',
  insufficient_data: 'Not enough data to predict this race yet.',
} as const

function kicker({ state, round, race_name }: RacePredictionResponse): string | null {
  if (round === null || race_name === null) return null
  const race = `Round ${round} · ${race_name}`
  return state === 'upcoming' ? `Upcoming: ${race}` : race
}

function summary({ state, basis }: RacePredictionResponse): string | null {
  if (basis === null) return null
  return state === 'completed'
    ? `The predicted order, based on ${BASIS_TEXT[basis]}, set against the result.`
    : `The predicted order, based on ${BASIS_TEXT[basis]}.`
}

function Opening({ prediction }: { prediction: RacePredictionResponse | undefined }) {
  const label = prediction ? kicker(prediction) : null
  const reason = prediction?.state === 'unavailable' ? prediction.unavailable_reason : null
  const text = prediction && prediction.state !== 'unavailable' ? summary(prediction) : null
  return (
    <header className="space-y-3 border-b-[3px] border-double border-jet pt-4 pb-6">
      {label && <Kicker>{label}</Kicker>}
      <h1 className="font-display text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
        Predictions
      </h1>
      {text && <Lede>{text}</Lede>}
      {reason && (
        <Lede>
          <i>{UNAVAILABLE_TEXT[reason]}</i>
        </Lede>
      )}
    </header>
  )
}

export default function PredictionsPage() {
  const race = useRacePrediction().data
  const championship = useChampionshipPrediction().data
  return (
    <div>
      <Opening prediction={race} />
      <RuledColumns template="1.4fr 1fr">
        <div className="space-y-12">
          <Reveal>
            <RacePredictionPanel />
          </Reveal>
          <Reveal delay={STAGGER_SECONDS} className="empty:hidden">
            <AccuracyFigures
              race={race?.backtest ?? null}
              championship={championship?.backtest ?? null}
            />
          </Reveal>
          <Reveal delay={STAGGER_SECONDS * 2}>
            <ChampionshipPanel />
          </Reveal>
        </div>
        <Reveal delay={STAGGER_SECONDS * 3}>
          <HowItWorks />
        </Reveal>
      </RuledColumns>
    </div>
  )
}
