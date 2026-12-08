import LatestPodium from '../components/home/LatestPodium'
import NextEventCard from '../components/home/NextEventCard'
import PhaseBanner from '../components/home/PhaseBanner'
import PredictionPreview from '../components/home/PredictionPreview'
import StandingsPreview from '../components/home/StandingsPreview'

export default function HomePage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Home</h1>
      <PhaseBanner />
      <NextEventCard />
      <LatestPodium />
      <StandingsPreview />
      <PredictionPreview />
    </div>
  )
}
