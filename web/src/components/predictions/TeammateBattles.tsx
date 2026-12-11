import { useTeammates } from '../../api/queries'
import type { TeammateBattle } from '../../api/types'
import { formatProbability } from '../../lib/predictionViz'
import SectionTitle from '../editorial/SectionTitle'
import TeamMark from './TeamMark'

function odds(first: number): string {
  return `${formatProbability(first)} to ${formatProbability(1 - first)}`
}

function Side({ name, chance, align }: { name: string; chance: number; align: 'left' | 'right' }) {
  return (
    <span className={`min-w-0 ${align === 'right' ? 'text-right' : ''}`}>
      <span className="block font-display text-2xl font-black leading-none tabular-nums">
        {formatProbability(chance)}
      </span>
      <span className="block truncate font-display font-bold">{name}</span>
    </span>
  )
}

function Battle({ battle }: { battle: TeammateBattle }) {
  const [first, second] = battle.drivers
  const { season_h2h } = battle
  return (
    <li className="space-y-2 border-b border-dotted border-jet/40 py-3">
      <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.2em]">
        <TeamMark constructorId={battle.constructor.id} />
        {battle.constructor.name}
      </p>
      <div className="grid grid-cols-2 gap-3">
        <Side name={first.family_name} chance={battle.p_a_ahead} align="left" />
        <Side name={second.family_name} chance={1 - battle.p_a_ahead} align="right" />
      </div>
      <span aria-hidden="true" className="flex h-3 bg-pennred">
        <span
          data-bar="split"
          className="block h-full bg-jet"
          style={{ width: `${battle.p_a_ahead * 100}%` }}
        />
      </span>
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
      <ul className="border-t border-jet md:grid md:grid-cols-2 md:gap-x-10">
        {data.teams.map((battle) => (
          <Battle key={battle.constructor.id} battle={battle} />
        ))}
      </ul>
    </section>
  )
}
