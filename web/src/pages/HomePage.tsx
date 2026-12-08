import LatestPodium from '../components/home/LatestPodium'
import NextEventCard from '../components/home/NextEventCard'
import PhaseBanner from '../components/home/PhaseBanner'

export default function HomePage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Home</h1>
      <PhaseBanner />
      <NextEventCard />
      <LatestPodium />
    </div>
  )
}
