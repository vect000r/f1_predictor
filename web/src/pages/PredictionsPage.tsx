import { useChampionshipPrediction, useRacePrediction } from '../api/queries'
import type { RacePredictionResponse } from '../api/types'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import RuledColumns from '../components/editorial/RuledColumns'
import Reveal from '../components/motion/Reveal'
import AccuracyFigures from '../components/predictions/AccuracyFigures'
import ChampionshipPanel from '../components/predictions/ChampionshipPanel'
import ConstructorsOdds from '../components/predictions/ConstructorsOdds'
import HowItWorks from '../components/predictions/HowItWorks'
import ModelNote from '../components/predictions/ModelNote'
import ProbabilityTable from '../components/predictions/ProbabilityTable'
import QualifyingOrder from '../components/predictions/QualifyingOrder'
import RacePredictionPanel from '../components/predictions/RacePredictionPanel'
import TeammateBattles from '../components/predictions/TeammateBattles'
import { toProbabilityEntries } from '../lib/predictionViz'

const STAGGER_SECONDS = 0.2
const BASIS_TEXT = {
  qualifying: 'the qualifying order',
  form: 'recent form (average finishing position over recent races)',
  model_pre_qualifying: 'the model, before qualifying',
  model_post_qualifying: 'the model, with the qualifying order',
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
    <header className="space-y-3 border-b-[3px] border-double border-jet pb-6">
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
  const probabilities = race ? toProbabilityEntries(race) : []
  const model = probabilities.length > 0 ? race?.model : null
  return (
    <div className="space-y-10 md:space-y-12">
      <Opening prediction={race} />
      <RuledColumns template="1.4fr 1fr" flush from="lg">
        <Reveal>
          <RacePredictionPanel />
        </Reveal>
        <div className="space-y-10">
          <Reveal delay={STAGGER_SECONDS}>
            <HowItWorks usesModel={Boolean(model)} />
          </Reveal>
          {model && (
            <Reveal className="empty:hidden">
              <ModelNote model={model} inSample={race?.in_sample ?? false} />
            </Reveal>
          )}
        </div>
      </RuledColumns>
      {probabilities.length > 0 && (
        <Reveal className="empty:hidden">
          <ProbabilityTable entries={probabilities} />
        </Reveal>
      )}
      <Reveal className="empty:hidden">
        <QualifyingOrder />
      </Reveal>
      <Reveal className="empty:hidden">
        <TeammateBattles />
      </Reveal>
      <Reveal className="empty:hidden">
        <AccuracyFigures
          race={race?.backtest ?? null}
          championship={championship?.backtest ?? null}
          calibration={race?.calibration}
        />
      </Reveal>
      <RuledColumns template="1.4fr 1fr" flush from="lg">
        <Reveal>
          <ChampionshipPanel />
        </Reveal>
        <Reveal delay={STAGGER_SECONDS} className="empty:hidden">
          <ConstructorsOdds
            constructors={championship?.constructors ?? []}
            isFinal={championship?.state === 'final'}
          />
        </Reveal>
      </RuledColumns>
    </div>
  )
}
