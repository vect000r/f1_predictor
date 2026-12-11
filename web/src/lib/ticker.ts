import type { DriverRef, RaceDetail } from '../api/types'

export interface TickerItem {
  key: string
  round: number
  text: string
}

interface Classified {
  position: number | null
  driver: DriverRef
}

function winnerName(rows: Classified[]): string | null {
  const winner = rows.find((row) => row.position === 1)
  return winner ? `${winner.driver.given_name} ${winner.driver.family_name}` : null
}

function raceItems({ round, results }: RaceDetail): TickerItem[] {
  const headlines = [
    { kind: 'race', label: 'Race won by', name: winnerName(results.race) },
    { kind: 'pole', label: 'Pole:', name: winnerName(results.qualifying) },
    { kind: 'sprint', label: 'Sprint won by', name: winnerName(results.sprint) },
  ]
  return headlines.flatMap(({ kind, label, name }) =>
    name === null ? [] : [{ key: `${round}-${kind}`, round, text: `${label} ${name}` }],
  )
}

export function tickerItems(races: RaceDetail[]): TickerItem[] {
  return [...races].sort((first, second) => second.round - first.round).flatMap(raceItems)
}
