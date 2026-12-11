import { useTeammates } from '../../api/queries'
import type { TeammateBattle } from '../../api/types'
import { formatProbability } from '../../lib/predictionViz'
import SectionTitle from '../editorial/SectionTitle'

function odds(first: number): string {
  return `${formatProbability(first)} to ${formatProbability(1 - first)}`
}

function Battle({ battle }: { battle: TeammateBattle }) {
  const [first, second] = battle.drivers
  const { season_h2h } = battle
  return (
    <li className="space-y-1 border-b border-dotted border-jet/40 py-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.2em]">
        {battle.constructor.name}
      </p>
      <div className="flex items-center gap-3">
        <span className="w-24 shrink-0 truncate font-display font-bold">{first.family_name}</span>
        <span aria-hidden="true" className="flex h-3 min-w-0 flex-1 bg-silver">
          <span
            data-bar="split"
            className="block h-full bg-jet"
            style={{ width: `${battle.p_a_ahead * 100}%` }}
          />
        </span>
        <span className="w-24 shrink-0 truncate text-right font-display font-bold">
          {second.family_name}
        </span>
      </div>
      <p className="text-sm tabular-nums">
        Race {odds(battle.p_a_ahead)} · Qualifying {odds(battle.quali_p_a_ahead)} · This season{' '}
        {season_h2h.a}–{season_h2h.b}
      </p>
    </li>
  )
}

export default function TeammateBattles() {
  const { data } = useTeammates()
  if (!data || data.state === 'unavailable' || data.teams.length === 0) return null
  return (
    <section aria-label="Teammate battles" className="space-y-3">
      <SectionTitle>Teammate battles</SectionTitle>
      <p>The chance that each driver finishes ahead of the other.</p>
      <ul className="border-t border-jet">
        {data.teams.map((battle) => (
          <Battle key={battle.constructor.id} battle={battle} />
        ))}
      </ul>
    </section>
  )
}
