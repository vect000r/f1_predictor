import ChampionshipPanel from '../components/predictions/ChampionshipPanel'
import HowItWorks from '../components/predictions/HowItWorks'
import RacePredictionPanel from '../components/predictions/RacePredictionPanel'

export default function PredictionsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Predictions</h1>
      <RacePredictionPanel />
      <ChampionshipPanel />
      <HowItWorks />
    </div>
  )
}
