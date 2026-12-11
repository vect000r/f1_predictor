import { describe, expect, it } from 'vitest'
import type {
  ChampionshipPredictionResponse,
  DriverStandingsResponse,
  ScheduleResponse,
  StatusResponse,
} from '../api/types'
import { formatDate } from './format'
import { buildHeadlines } from './headlines'

function status(overrides: Partial<StatusResponse> = {}): StatusResponse {
  return {
    phase: 'in_season',
    season: 2031,
    standings_season: 2031,
    latest_completed_round: 4,
    next_event: null,
    last_sync_at: null,
    last_sync_status: null,
    ...overrides,
  }
}

function standings(...points: number[]): DriverStandingsResponse {
  return {
    season: 2031,
    round: 4,
    standings: points.map((value, index) => ({
      position: index + 1,
      driver: { id: `d${index}`, code: null, given_name: 'Test', family_name: `Driver${index}` },
      constructor: null,
      points: value,
      wins: 3 - index,
    })),
  }
}

const SCHEDULE = {
  season: 2031,
  races: [
    { name: 'Dropped Grand Prix', date: '2031-02-01', status: 'cancelled' },
    { name: 'Opening Grand Prix', date: '2031-03-01', status: 'upcoming' },
    { name: 'Second Grand Prix', date: '2031-03-15', status: 'upcoming' },
  ],
} as unknown as ScheduleResponse

const PROJECTED = {
  season: 2031,
  state: 'projected',
  entries: [{ driver: standings(1).standings[0].driver, projected_points: 301.6 }],
} as unknown as ChampionshipPredictionResponse

describe('buildHeadlines', () => {
  it('announces the first race that is not cancelled before the season', () => {
    const result = buildHeadlines({
      status: status({ phase: 'pre_season', latest_completed_round: null }),
      schedule: SCHEDULE,
    })

    expect(result).toEqual({
      kicker: 'Season 2031 · Pre-season',
      headline: 'Season 2031 opens at',
      emphasis: 'Opening Grand Prix.',
      lede: `2 races on the calendar, starting ${formatDate('2031-03-01')}.`,
    })
  })

  it('names the leader, the margin and the projection in season', () => {
    const result = buildHeadlines({
      status: status(),
      standings: standings(100, 88),
      championship: PROJECTED,
    })

    expect(result).toEqual({
      kicker: 'Season 2031 · After round 4',
      headline: 'Driver0 leads',
      emphasis: 'by 12 points.',
      lede:
        'Test Driver0 had 100 points after round 4, ahead of Test Driver1 on 88. ' +
        'The model projects Test Driver0 to finish on 302 points.',
    })
  })

  it('uses the singular and handles a tie', () => {
    expect(buildHeadlines({ status: status(), standings: standings(10, 9) }).emphasis).toBe(
      'by 1 point.',
    )
    expect(buildHeadlines({ status: status(), standings: standings(10, 10) }).emphasis).toBe(
      'level on points.',
    )
  })

  it('names the champion without claiming when the title was decided', () => {
    const result = buildHeadlines({
      status: status({ phase: 'off_season' }),
      standings: standings(200, 150),
      schedule: SCHEDULE,
    })

    expect(result).toEqual({
      kicker: 'Season 2031 · Final',
      headline: 'Driver0 took the title',
      emphasis: 'by 50 points.',
      lede: 'Test Driver0 finished on 200 points, with 3 wins from 2 rounds. Test Driver1 finished second on 150.',
    })
    expect(JSON.stringify(result)).not.toMatch(/to spare/)
  })

  it('treats a final championship as decided', () => {
    const result = buildHeadlines({
      status: status(),
      standings: standings(200, 150),
      championship: { ...PROJECTED, state: 'final' },
    })

    expect(result.kicker).toBe('Season 2031 · Final')
  })

  it.each([
    ['pre_season', 'is about to begin.'],
    ['in_season', 'is under way.'],
    ['off_season', 'is complete.'],
  ] as const)('falls back without schedule or standings in %s', (phase, emphasis) => {
    const result = buildHeadlines({ status: status({ phase }) })

    expect(result).toMatchObject({ headline: 'Season 2031', emphasis, lede: null })
  })

  it('ignores standings from another season', () => {
    const result = buildHeadlines({
      status: status(),
      standings: { ...standings(100), season: 2030 },
    })

    expect(result.emphasis).toBe('is under way.')
  })

  it('stays generic without a status or a season', () => {
    expect(buildHeadlines({}).lede).toBeNull()
    expect(buildHeadlines({ status: status({ season: null }) }).lede).toBe(
      'No data yet. The first sync is still running.',
    )
  })
})
