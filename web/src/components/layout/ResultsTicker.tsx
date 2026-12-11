import { useRace, useSchedule, useStatus } from '../../api/queries'
import { tickerItems } from '../../lib/ticker'
import Ticker from '../motion/Ticker'

export default function ResultsTicker() {
  const season = useStatus().data?.season ?? undefined
  const schedule = useSchedule(season)
  const [latest, previous, earliest] = (schedule.data?.races ?? [])
    .filter((race) => race.status === 'completed')
    .map((race) => race.round)
    .sort((first, second) => second - first)
  const races = [useRace(season, latest), useRace(season, previous), useRace(season, earliest)]
  const items = tickerItems(races.flatMap((race) => (race.data ? [race.data] : [])))
  if (items.length === 0) return null
  return (
    <section aria-label="Latest results" className="bg-jet text-[13px] text-paper">
      <Ticker>
        {items.map((item) => (
          <span key={item.key}>
            <b className="text-caramel">R{item.round}</b> {item.text}
          </span>
        ))}
      </Ticker>
    </section>
  )
}
