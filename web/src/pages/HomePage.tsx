import { useRacePrediction } from '../api/queries'
import RuledColumns from '../components/editorial/RuledColumns'
import ConstructorsPreview from '../components/home/ConstructorsPreview'
import Hero from '../components/home/Hero'
import LatestPodium from '../components/home/LatestPodium'
import NextEventCard from '../components/home/NextEventCard'
import PredictionPreview from '../components/home/PredictionPreview'
import StandingsPreview from '../components/home/StandingsPreview'
import Reveal from '../components/motion/Reveal'

const STAGGER_SECONDS = 0.2

export default function HomePage() {
  const prediction = useRacePrediction()
  const hasQuote = prediction.data?.backtest !== null
  return (
    <div>
      <Hero />
      <NextEventCard />
      <RuledColumns template={hasQuote ? '1fr 1fr 1fr' : '1fr 1fr'}>
        <Reveal>
          <StandingsPreview />
        </Reveal>
        <Reveal delay={STAGGER_SECONDS}>
          <ConstructorsPreview />
        </Reveal>
        {hasQuote && (
          <Reveal delay={STAGGER_SECONDS * 2}>
            <PredictionPreview />
          </Reveal>
        )}
      </RuledColumns>
      <Reveal delay={STAGGER_SECONDS}>
        <LatestPodium />
      </Reveal>
    </div>
  )
}
