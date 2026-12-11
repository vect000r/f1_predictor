import { useRacePrediction } from '../api/queries'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import RuledColumns from '../components/editorial/RuledColumns'
import Reveal from '../components/motion/Reveal'
import ChampionshipPanel from '../components/predictions/ChampionshipPanel'
import HowItWorks from '../components/predictions/HowItWorks'
import RacePredictionPanel from '../components/predictions/RacePredictionPanel'

const STAGGER_SECONDS = 0.2

export default function PredictionsPage() {
  const round = useRacePrediction().data?.round
  return (
    <div>
      <div className="space-y-3 border-b border-jet pt-4 pb-6">
        <Kicker>The model</Kicker>
        <h1 className="font-display text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[64px]">
          Predictions
        </h1>
        <Lede>How the model sees {round ? `round ${round}` : 'the next race'}.</Lede>
      </div>
      <RuledColumns template="1.4fr 1fr">
        <div className="space-y-10">
          <Reveal>
            <RacePredictionPanel />
          </Reveal>
          <Reveal delay={STAGGER_SECONDS}>
            <ChampionshipPanel />
          </Reveal>
        </div>
        <Reveal delay={STAGGER_SECONDS * 2}>
          <HowItWorks />
        </Reveal>
      </RuledColumns>
    </div>
  )
}
