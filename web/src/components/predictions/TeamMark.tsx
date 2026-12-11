import { teamColor } from '../../lib/teamColors'

export default function TeamMark({ constructorId }: { constructorId: string | undefined }) {
  return (
    <span
      aria-hidden="true"
      data-team-mark={constructorId ?? ''}
      className="inline-block size-2.5 shrink-0 border border-jet"
      style={{ backgroundColor: teamColor(constructorId) }}
    />
  )
}
