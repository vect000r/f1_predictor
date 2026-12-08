import type { SessionKind } from '../api/types'

export const SESSION_LABELS: Record<SessionKind, string> = {
  qualifying: 'Qualifying',
  sprint_qualifying: 'Sprint qualifying',
  sprint: 'Sprint',
  race: 'Race',
}
